'use strict';

const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { DatabaseSync } = require('node:sqlite');
const { parseCsv, prepareRows, MAX_BYTES } = require('./imports/csv');
const ledger = require('./accounting/ledger');
const stock = require('./inventory/stock');
const purchasing = require('./purchasing/receipts');
const { hashPassword, verifyPassword, DUMMY_HASH } = require('./lib/passwords');
const { DEFAULT_TZ, businessDate, businessDayRangeUtc } = require('./lib/time');

const DATA_DIR = process.env.SHARRICORE_DATA_DIR || path.join(__dirname, '..', 'data');
fs.mkdirSync(DATA_DIR, { recursive: true });
const db = new DatabaseSync(path.join(DATA_DIR, 'sharricore.sqlite'));
db.exec('PRAGMA foreign_keys=ON; PRAGMA journal_mode=WAL;');

db.exec(`
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, full_name TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'Owner Administrator', active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, sku TEXT UNIQUE NOT NULL, name TEXT NOT NULL, barcode TEXT UNIQUE, price_cents INTEGER NOT NULL CHECK(price_cents>=0), stock INTEGER NOT NULL DEFAULT 0 CHECK(stock>=0), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY, receipt_no TEXT UNIQUE NOT NULL, total_cents INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sale_items(id INTEGER PRIMARY KEY, sale_id INTEGER NOT NULL REFERENCES sales(id), product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL CHECK(quantity>0), unit_cents INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS journal_entries(id INTEGER PRIMARY KEY, source TEXT NOT NULL, source_id INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS journal_lines(id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL REFERENCES journal_entries(id), account_code TEXT NOT NULL, debit_cents INTEGER NOT NULL DEFAULT 0, credit_cents INTEGER NOT NULL DEFAULT 0, CHECK(debit_cents>=0 AND credit_cents>=0));
CREATE TABLE IF NOT EXISTS audit_events(id INTEGER PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS migration_jobs(id INTEGER PRIMARY KEY, source_name TEXT NOT NULL, status TEXT NOT NULL, manifest_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY, name TEXT NOT NULL, tax_number TEXT UNIQUE, email TEXT, phone TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS suppliers(id INTEGER PRIMARY KEY, name TEXT NOT NULL, tax_number TEXT UNIQUE, email TEXT, phone TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS import_jobs(id INTEGER PRIMARY KEY, source_name TEXT NOT NULL, category TEXT NOT NULL, source_sha256 TEXT NOT NULL, status TEXT NOT NULL, manifest_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS import_staging(id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES import_jobs(id) ON DELETE CASCADE, row_number INTEGER NOT NULL, payload_json TEXT, status TEXT NOT NULL, message TEXT NOT NULL DEFAULT '', UNIQUE(job_id,row_number));
CREATE TABLE IF NOT EXISTS import_mappings(id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES import_jobs(id), source_row INTEGER NOT NULL, category TEXT NOT NULL, source_key TEXT NOT NULL, target_id INTEGER NOT NULL, UNIQUE(job_id,source_row));
CREATE TABLE IF NOT EXISTS idempotency_keys(key TEXT PRIMARY KEY, scope TEXT NOT NULL, actor TEXT NOT NULL, status INTEGER NOT NULL, response_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_sessions_user_expiry ON sessions(user_id, expires_at);
CREATE INDEX IF NOT EXISTS idx_sales_created ON sales(created_at);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_events(created_at);
`);
db.prepare('INSERT OR IGNORE INTO schema_migrations(version,name) VALUES(1,?)').run('legacy-core-baseline');
ledger.migrate(db);
db.prepare('INSERT OR IGNORE INTO schema_migrations(version,name) VALUES(2,?)').run('accounting-ledger-and-periods');
stock.migrate(db);
db.prepare('INSERT OR IGNORE INTO schema_migrations(version,name) VALUES(3,?)').run('auditable-stock-movements');
purchasing.migrate(db);
db.prepare('INSERT OR IGNORE INTO schema_migrations(version,name) VALUES(4,?)').run('transactional-goods-receipts');

function ensureColumn(table, column, definition) {
  const columns = db.prepare(`PRAGMA table_info(${table})`).all();
  if (!columns.some(c => c.name === column)) db.exec(`ALTER TABLE ${table} ADD COLUMN ${column} ${definition}`);
}
ensureColumn('products', 'cost_cents', 'INTEGER NOT NULL DEFAULT 0');
ensureColumn('sale_items', 'unit_cost_cents', 'INTEGER NOT NULL DEFAULT 0');
try {
  db.exec('CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_lower ON users(lower(username))');
} catch (error) {
  console.error('Could not create case-insensitive username index:', error.message);
}
db.prepare('INSERT OR IGNORE INTO schema_migrations(version,name) VALUES(5,?)').run('costing-idempotency-and-hardening');
db.prepare('DELETE FROM sessions WHERE expires_at<=?').run(Date.now());

const SALES_ROLES = new Set(['Owner Administrator', 'System Administrator', 'Cashier', 'Sales Operator', 'Sales Manager']);
const WAREHOUSE_ROLES = new Set(['Owner Administrator', 'System Administrator', 'Warehouse Manager']);
const ACCOUNTING_ROLES = new Set(['Owner Administrator', 'Finance Administrator', 'Accountant']);
const PURCHASING_ROLES = new Set(['Owner Administrator', 'System Administrator', 'Purchasing Manager', 'Finance Administrator', 'Accountant']);
const ALL_ROLES = ['System Administrator', 'Finance Administrator', 'Accountant', 'Finance Operator', 'Warehouse Manager', 'Warehouse Operator', 'Cashier', 'Sales Manager', 'Sales Operator', 'Purchasing Manager', 'HR Manager', 'HR Operator', 'Auditor', 'Read-Only User'];
const USERNAME_RE = /^[a-zA-Z0-9._-]{3,40}$/;
const REMOTE_MODE = Boolean(process.env.HOST && !['127.0.0.1', 'localhost', '::1'].includes(process.env.HOST));

function bad(message, statusCode = 400) {
  const error = Error(message);
  error.statusCode = statusCode;
  return error;
}
function isSqliteError(error) {
  return Boolean(error && typeof error.code === 'string' && error.code.startsWith('SQLITE'));
}
function audit(actor, action, details = '') {
  db.prepare('INSERT INTO audit_events(actor,action,details) VALUES(?,?,?)').run(actor, action, details);
}
function send(res, status, value) {
  res.writeHead(status, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' });
  res.end(JSON.stringify(value));
}
async function readBody(req, limit = 12 * 1024 * 1024) {
  const chunks = [];
  let bytes = 0;
  for await (const chunk of req) {
    bytes += chunk.length;
    if (bytes > limit) throw bad('Kërkesa tejkalon kufirin e lejuar', 413);
    chunks.push(chunk);
  }
  if (!bytes) return {};
  const raw = Buffer.concat(chunks).toString('utf8');
  try { return JSON.parse(raw); } catch { throw bad('Invalid JSON body'); }
}
function tokenHash(req) {
  return crypto.createHash('sha256').update((req.headers.authorization || '').replace(/^Bearer /, '')).digest('hex');
}
function auth(req) {
  const token = (req.headers.authorization || '').replace(/^Bearer /, '');
  if (!token) return null;
  const row = db.prepare('SELECT users.* FROM sessions JOIN users ON users.id=sessions.user_id WHERE token_hash=? AND expires_at>? AND active=1').get(tokenHash(req), Date.now());
  return row || null;
}
function authorized(req, res) {
  const user = auth(req);
  if (!user) send(res, 401, { error: 'Autentifikimi kërkohet' });
  return user;
}
function accountId(code) {
  const row = db.prepare('SELECT id FROM accounts WHERE code=?').get(code);
  if (!row) throw Error(`Missing account ${code}`);
  return row.id;
}
function hostAllowed(req) {
  if (REMOTE_MODE) return true;
  const host = String(req.headers.host || '');
  if (!host) return true;
  try {
    const hostname = new URL(`http://${host}`).hostname;
    return hostname === '127.0.0.1' || hostname === 'localhost' || hostname === '::1' || hostname === '[::1]';
  } catch { return false; }
}
function originAllowed(req) {
  if (REMOTE_MODE) return true;
  const origin = req.headers.origin;
  if (!origin) return true;
  try {
    const parsed = new URL(origin);
    const host = parsed.hostname;
    const address = server.address();
    const portOk = !address || !parsed.port || Number(parsed.port) === address.port;
    return (host === '127.0.0.1' || host === 'localhost' || host === '::1' || host === '[::1]') && portOk;
  } catch { return false; }
}

const loginAttempts = new Map();
function throttleKey(req) { return req.socket.remoteAddress || 'unknown'; }
function pruneThrottle(now) {
  if (loginAttempts.size < 1000) return;
  for (const [key, entry] of loginAttempts) if (entry.until <= now) loginAttempts.delete(key);
}
function recordFailure(key, now) {
  const old = loginAttempts.get(key);
  loginAttempts.set(key, { count: old && old.until > now ? old.count + 1 : 1, until: old && old.until > now ? old.until : now + 15 * 60 * 1000 });
  pruneThrottle(now);
}

const publicDir = path.resolve(__dirname, '..', 'public');
const MIME = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon', '.json': 'application/json' };

const server = http.createServer(async (req, res) => {
  res.setHeader('x-content-type-options', 'nosniff');
  res.setHeader('x-frame-options', 'DENY');
  res.setHeader('referrer-policy', 'no-referrer');
  res.setHeader('permissions-policy', 'camera=(), microphone=(), geolocation=()');
  res.setHeader('content-security-policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'");
  try {
    if (!hostAllowed(req)) return send(res, 403, { error: 'Host nuk lejohet' });
    const url = new URL(req.url, 'http://localhost');
    const route = url.pathname;

    if (route.startsWith('/api/') && !['GET', 'HEAD'].includes(req.method)) {
      if (!originAllowed(req)) return send(res, 403, { error: 'Origjina nuk lejohet' });
      const contentType = String(req.headers['content-type'] || '');
      if (!/^application\/json\b/i.test(contentType)) return send(res, 415, { error: 'Kërkohet application/json' });
    }

    if (req.method === 'GET' && route === '/api/health') {
      db.prepare('SELECT 1').get();
      return send(res, 200, { status: 'ok', product: 'SharriCore ERP 2026', version: '0.3.0', database: 'SQLite' });
    }
    if (req.method === 'GET' && route === '/api/setup/status') {
      return send(res, 200, { enrollmentRequired: db.prepare('SELECT count(*) n FROM users').get().n === 0 });
    }
    if (req.method === 'POST' && route === '/api/setup/enroll') {
      const b = await readBody(req);
      if (typeof b.username !== 'string' || !USERNAME_RE.test(b.username) || typeof b.fullName !== 'string' || !b.fullName.trim() || b.fullName.trim().length > 120 || typeof b.password !== 'string' || b.password.length < 12 || b.password.length > 1024) {
        return send(res, 400, { error: 'Përdoruesi, emri dhe fjalëkalimi me së paku 12 karaktere kërkohen' });
      }
      const passwordHash = await hashPassword(b.password);
      db.exec('BEGIN IMMEDIATE');
      try {
        if (db.prepare('SELECT count(*) n FROM users').get().n > 0) { db.exec('ROLLBACK'); return send(res, 409, { error: 'Pronari është regjistruar tashmë' }); }
        const result = db.prepare('INSERT INTO users(username,full_name,password_hash) VALUES(?,?,?)').run(b.username, b.fullName.trim(), passwordHash);
        audit(b.username, 'owner_enrolled');
        db.exec('COMMIT');
        return send(res, 201, { id: Number(result.lastInsertRowid), message: 'Llogaria fillestare e pronarit u krijua.' });
      } catch (error) {
        db.exec('ROLLBACK');
        if (isSqliteError(error) && /UNIQUE/i.test(error.message)) return send(res, 409, { error: 'Pronari është regjistruar tashmë' });
        throw error;
      }
    }
    if (req.method === 'POST' && route === '/api/login') {
      const now = Date.now();
      const key = throttleKey(req);
      const attempts = loginAttempts.get(key);
      if (attempts && attempts.until > now && attempts.count >= 8) {
        res.setHeader('retry-after', String(Math.ceil((attempts.until - now) / 1000)));
        return send(res, 429, { error: 'Shumë tentativa. Provoni më vonë.' });
      }
      const b = await readBody(req);
      if (typeof b.username !== 'string' || typeof b.password !== 'string' || b.username.length > 100 || b.password.length > 1024) {
        return send(res, 400, { error: 'Përdoruesi dhe fjalëkalimi kërkohen' });
      }
      const user = db.prepare('SELECT * FROM users WHERE lower(username)=lower(?) AND active=1').get(b.username);
      let valid = false;
      if (user) valid = await verifyPassword(b.password, user.password_hash);
      else await verifyPassword(b.password, DUMMY_HASH);
      if (!user || !valid) {
        recordFailure(key, now);
        audit(b.username, 'login_failed');
        return send(res, 401, { error: 'Përdoruesi ose fjalëkalimi është i pasaktë' });
      }
      loginAttempts.delete(key);
      db.prepare('DELETE FROM sessions WHERE expires_at<=?').run(now);
      const token = crypto.randomBytes(32).toString('base64url');
      db.prepare('INSERT INTO sessions(token_hash,user_id,expires_at) VALUES(?,?,?)').run(crypto.createHash('sha256').update(token).digest('hex'), user.id, now + 8 * 3600000);
      audit(user.username, 'login_success');
      return send(res, 200, { token, user: { username: user.username, fullName: user.full_name, role: user.role } });
    }

    if (route.startsWith('/api/')) {
      const user = authorized(req, res);
      if (!user) return;

      if (req.method === 'GET' && route === '/api/users') {
        if (user.role !== 'Owner Administrator') return send(res, 403, { error: 'Kërkohet roli pronar' });
        return send(res, 200, db.prepare('SELECT id,username,full_name,role,active,created_at FROM users ORDER BY id').all());
      }
      if (req.method === 'POST' && route === '/api/users') {
        if (user.role !== 'Owner Administrator') return send(res, 403, { error: 'Kërkohet roli pronar' });
        const b = await readBody(req);
        if (typeof b.username !== 'string' || !USERNAME_RE.test(b.username) || typeof b.fullName !== 'string' || !b.fullName.trim() || b.fullName.trim().length > 120 || typeof b.password !== 'string' || b.password.length < 12 || b.password.length > 1024 || !ALL_ROLES.includes(b.role)) {
          return send(res, 400, { error: 'Përdoruesi, emri, fjalëkalimi ≥12 karaktere dhe roli valid kërkohen' });
        }
        if (db.prepare('SELECT id FROM users WHERE lower(username)=lower(?)').get(b.username)) return send(res, 409, { error: 'Përdoruesi ekziston' });
        const passwordHash = await hashPassword(b.password);
        try {
          const r = db.prepare('INSERT INTO users(username,full_name,password_hash,role) VALUES(?,?,?,?)').run(b.username, b.fullName.trim(), passwordHash, b.role);
          audit(user.username, 'user_created', `${b.username}:${b.role}`);
          return send(res, 201, { id: Number(r.lastInsertRowid) });
        } catch (error) {
          if (isSqliteError(error) && /UNIQUE/i.test(error.message)) return send(res, 409, { error: 'Përdoruesi ekziston' });
          throw error;
        }
      }
      if (req.method === 'POST' && route === '/api/password') {
        const b = await readBody(req);
        if (typeof b.currentPassword !== 'string' || !(await verifyPassword(b.currentPassword, user.password_hash))) return send(res, 401, { error: 'Fjalëkalimi aktual nuk është i saktë' });
        if (typeof b.newPassword !== 'string' || b.newPassword.length < 14 || b.newPassword.length > 1024) return send(res, 400, { error: 'Fjalëkalimi i ri duhet të ketë së paku 14 karaktere' });
        const passwordHash = await hashPassword(b.newPassword);
        db.prepare('UPDATE users SET password_hash=? WHERE id=?').run(passwordHash, user.id);
        db.prepare('DELETE FROM sessions WHERE user_id=?').run(user.id);
        audit(user.username, 'password_changed', 'All sessions revoked');
        return send(res, 200, { ok: true, reauthenticate: true });
      }
      if (req.method === 'PATCH' && route.startsWith('/api/users/') && route.endsWith('/status') && /^\d+$/.test(route.split('/')[3])) {
        if (user.role !== 'Owner Administrator') return send(res, 403, { error: 'Kërkohet roli pronar' });
        const id = Number(route.split('/')[3]);
        if (id === user.id) return send(res, 409, { error: 'Nuk mund të çaktivizoni llogarinë tuaj' });
        const target = db.prepare('SELECT id,username,role,active FROM users WHERE id=?').get(id);
        if (!target) return send(res, 404, { error: 'Llogaria nuk u gjet' });
        const b = await readBody(req);
        if (typeof b.active !== 'boolean') return send(res, 400, { error: 'Statusi aktiv është i kërkuar' });
        if (target.role === 'Owner Administrator' && !b.active && db.prepare("SELECT count(*) n FROM users WHERE role='Owner Administrator' AND active=1").get().n <= 1) {
          return send(res, 409, { error: 'Duhet të mbetet së paku një pronar aktiv' });
        }
        db.prepare('UPDATE users SET active=? WHERE id=?').run(b.active ? 1 : 0, id);
        if (!b.active) db.prepare('DELETE FROM sessions WHERE user_id=?').run(id);
        audit(user.username, b.active ? 'user_reactivated' : 'user_disabled', target.username);
        return send(res, 200, { ok: true });
      }
      if (req.method === 'POST' && route === '/api/logout') {
        db.prepare('DELETE FROM sessions WHERE token_hash=?').run(tokenHash(req));
        audit(user.username, 'logout');
        return send(res, 200, { ok: true });
      }
      if (req.method === 'GET' && route === '/api/summary') {
        const products = db.prepare('SELECT count(*) n,coalesce(sum(stock*cost_cents),0) valuation FROM products').get();
        const range = businessDayRangeUtc(new Date(), DEFAULT_TZ);
        const sales = db.prepare('SELECT count(*) n,coalesce(sum(total_cents),0) total FROM sales WHERE created_at>=? AND created_at<?').get(range.start, range.end);
        return send(res, 200, { products: Number(products.n), inventoryValueCents: Number(products.valuation), todaySales: Number(sales.total), todayTransactions: Number(sales.n), businessDate: businessDate(new Date(), DEFAULT_TZ), timeZone: DEFAULT_TZ });
      }
      if (req.method === 'GET' && route === '/api/products') {
        return send(res, 200, db.prepare('SELECT id,sku,name,barcode,price_cents,cost_cents,stock FROM products ORDER BY name').all());
      }
      if (req.method === 'POST' && route === '/api/products') {
        if (!WAREHOUSE_ROLES.has(user.role)) return send(res, 403, { error: 'Roli nuk mund të krijojë produkte' });
        const b = await readBody(req);
        const stockQty = b.stock ?? 0;
        const costCents = b.costCents ?? 0;
        const sku = typeof b.sku === 'string' ? b.sku.trim() : '';
        const name = typeof b.name === 'string' ? b.name.trim() : '';
        const barcode = b.barcode == null || b.barcode === '' ? null : (typeof b.barcode === 'string' && b.barcode.trim().length <= 64 ? b.barcode.trim() : undefined);
        if (!sku || sku.length > 64 || !name || name.length > 200 || barcode === undefined || typeof b.priceCents !== 'number' || !Number.isSafeInteger(b.priceCents) || b.priceCents < 0 ||
            !Number.isSafeInteger(stockQty) || stockQty < 0 || stockQty > 1000000000 || !Number.isSafeInteger(costCents) || costCents < 0) {
          return send(res, 400, { error: 'Të dhënat e produktit nuk janë valide' });
        }
        db.exec('BEGIN IMMEDIATE');
        try {
          const r = db.prepare('INSERT INTO products(sku,name,barcode,price_cents,stock,cost_cents) VALUES(?,?,?,?,?,?)').run(sku, name, barcode, b.priceCents, stockQty, costCents);
          const id = Number(r.lastInsertRowid);
          if (stockQty > 0) {
            stock.record(db, id, stockQty, 'Opening stock', user.username, 'opening', id);
            const valuation = stockQty * costCents;
            if (!Number.isSafeInteger(valuation)) throw bad('Vlera e stokut tejkalon kufirin e sigurt');
            if (valuation > 0) {
              ledger.createEntryInTransaction(db, {
                date: businessDate(new Date(), DEFAULT_TZ), description: `Opening stock ${sku}`, source: 'opening_stock', sourceId: String(id),
                lines: [{ accountId: accountId('1200'), debitCents: valuation, description: 'Opening inventory' }, { accountId: accountId('3000'), creditCents: valuation, description: 'Owner equity' }]
              }, user.username, audit);
            }
          }
          audit(user.username, 'product_created', sku);
          db.exec('COMMIT');
          return send(res, 201, { id });
        } catch (error) {
          db.exec('ROLLBACK');
          if (isSqliteError(error) && /UNIQUE/i.test(error.message)) return send(res, 409, { error: 'SKU ose barkodi ekziston' });
          throw error;
        }
      }
      if (req.method === 'POST' && route === '/api/sales') {
        if (!SALES_ROLES.has(user.role)) return send(res, 403, { error: 'Roli nuk mund të regjistrojë shitje' });
        const b = await readBody(req);
        if (!b || !Array.isArray(b.items) || !b.items.length || b.items.length > 200) return send(res, 400, { error: 'Shitja duhet të ketë produkte' });
        const wanted = new Map();
        for (const item of b.items) {
          if (!item || !Number.isSafeInteger(item.productId) || item.productId < 1 || !Number.isSafeInteger(item.quantity) || item.quantity < 1 || item.quantity > 1000000) {
            return send(res, 400, { error: 'Artikull shitjeje i pavlefshëm' });
          }
          const qty = (wanted.get(item.productId) || 0) + item.quantity;
          if (!Number.isSafeInteger(qty) || qty > 1000000) return send(res, 400, { error: 'Sasia tejkalon kufirin' });
          wanted.set(item.productId, qty);
        }
        let idemKey = typeof req.headers['idempotency-key'] === 'string' ? req.headers['idempotency-key'].trim() : '';
        if (!idemKey && typeof b.idempotencyKey === 'string') idemKey = b.idempotencyKey.trim();
        if (idemKey && (idemKey.length < 8 || idemKey.length > 128)) return send(res, 400, { error: 'Idempotency key i pavlefshëm' });
        db.exec('BEGIN IMMEDIATE');
        try {
          if (idemKey) {
            const existing = db.prepare("SELECT status,response_json FROM idempotency_keys WHERE key=? AND scope='sales'").get(idemKey);
            if (existing) {
              db.exec('COMMIT');
              return send(res, existing.status, JSON.parse(existing.response_json));
            }
          }
          let total = 0, totalCost = 0;
          const items = [];
          for (const [productId, qty] of wanted) {
            const product = db.prepare('SELECT id,price_cents,cost_cents,stock FROM products WHERE id=?').get(productId);
            if (!product || product.stock < qty) throw bad(`Stok i pamjaftueshëm ose produkt i panjohur: ${productId}`);
            const lineTotal = product.price_cents * qty;
            const lineCost = product.cost_cents * qty;
            if (!Number.isSafeInteger(total + lineTotal) || !Number.isSafeInteger(totalCost + lineCost)) throw bad('Vlera tejkalon kufirin e sigurt');
            total += lineTotal;
            totalCost += lineCost;
            items.push({ product, qty, lineTotal, lineCost });
          }
          const receipt = `SC-${Date.now()}-${crypto.randomBytes(3).toString('hex').toUpperCase()}`;
          const sale = db.prepare('INSERT INTO sales(receipt_no,total_cents) VALUES(?,?)').run(receipt, total);
          const saleId = Number(sale.lastInsertRowid);
          for (const x of items) {
            db.prepare('INSERT INTO sale_items(sale_id,product_id,quantity,unit_cents,unit_cost_cents) VALUES(?,?,?,?,?)').run(saleId, x.product.id, x.qty, x.product.price_cents, x.product.cost_cents);
            const updated = db.prepare('UPDATE products SET stock=stock-? WHERE id=? AND stock>=?').run(x.qty, x.product.id, x.qty);
            if (updated.changes !== 1) throw bad(`Stok i pamjaftueshëm: ${x.product.id}`);
            stock.record(db, x.product.id, -x.qty, 'POS sale', user.username, 'sale', saleId);
          }
          const lines = [];
          if (total > 0) {
            lines.push({ accountId: accountId('1000'), debitCents: total, description: `POS sale ${receipt}` });
            lines.push({ accountId: accountId('4000'), creditCents: total, description: `POS sale ${receipt}` });
          }
          if (totalCost > 0) {
            lines.push({ accountId: accountId('5000'), debitCents: totalCost, description: `Cost of POS sale ${receipt}` });
            lines.push({ accountId: accountId('1200'), creditCents: totalCost, description: `Cost of POS sale ${receipt}` });
          }
          if (lines.length) {
            ledger.createEntryInTransaction(db, { date: businessDate(new Date(), DEFAULT_TZ), description: `POS sale ${receipt}`, source: 'pos_sale', sourceId: String(saleId), lines }, user.username, audit);
          }
          const result = { saleId, receipt, totalCents: total };
          if (idemKey) db.prepare('INSERT INTO idempotency_keys(key,scope,actor,status,response_json) VALUES(?,?,?,?,?)').run(idemKey, 'sales', user.username, 201, JSON.stringify(result));
          audit(user.username, 'sale_completed', result.receipt);
          db.exec('COMMIT');
          return send(res, 201, result);
        } catch (error) {
          db.exec('ROLLBACK');
          throw error;
        }
      }
      if (req.method === 'GET' && route === '/api/purchasing/receipts') {
        const limit = url.searchParams.has('limit') ? Number(url.searchParams.get('limit')) : 100;
        const offset = url.searchParams.has('offset') ? Number(url.searchParams.get('offset')) : 0;
        if (!Number.isSafeInteger(limit) || limit < 1 || !Number.isSafeInteger(offset) || offset < 0) return send(res, 400, { error: 'Invalid pagination parameters' });
        return send(res, 200, purchasing.list(db, limit, offset));
      }
      if (req.method === 'POST' && route === '/api/purchasing/receipts') {
        if (!PURCHASING_ROLES.has(user.role)) return send(res, 403, { error: 'Roli nuk mund të regjistrojë pranime' });
        try {
          return send(res, 201, purchasing.receive(db, await readBody(req), user.username, audit));
        } catch (error) {
          if (error.code === 'SQLITE_CONSTRAINT_UNIQUE' || error.code === 'DUPLICATE_DOCUMENT') return send(res, 409, { error: 'Numri i dokumentit ekziston' });
          if (isSqliteError(error)) throw error;
          return send(res, error.statusCode || 400, { error: error.message });
        }
      }
      if (req.method === 'GET' && route === '/api/inventory/movements') {
        const pid = Number(url.searchParams.get('productId'));
        const limit = url.searchParams.has('limit') ? Number(url.searchParams.get('limit')) : 100;
        const offset = url.searchParams.has('offset') ? Number(url.searchParams.get('offset')) : 0;
        if (!Number.isSafeInteger(pid) || pid < 1 || !Number.isSafeInteger(limit) || !Number.isSafeInteger(offset) || offset < 0) return send(res, 400, { error: 'Product and pagination parameters are required' });
        return send(res, 200, stock.history(db, pid, limit, offset));
      }
      if (req.method === 'POST' && route === '/api/inventory/adjustments') {
        if (!WAREHOUSE_ROLES.has(user.role)) return send(res, 403, { error: 'Roli nuk mund të rregullojë stokun' });
        try {
          return send(res, 201, stock.adjust(db, await readBody(req), user.username, audit));
        } catch (error) {
          if (isSqliteError(error)) throw error;
          return send(res, error.statusCode || 400, { error: error.message });
        }
      }
      if (req.method === 'GET' && route === '/api/accounting/accounts') {
        return send(res, 200, db.prepare('SELECT id,code,name,type,normal_side,active FROM accounts ORDER BY code').all());
      }
      if (req.method === 'POST' && route === '/api/accounting/accounts') {
        if (!ACCOUNTING_ROLES.has(user.role)) return send(res, 403, { error: 'Kërkohet leje kontabël' });
        const b = await readBody(req);
        if (typeof b.code !== 'string' || !/^[0-9A-Za-z.-]{2,20}$/.test(b.code) || typeof b.name !== 'string' || !b.name.trim() || b.name.length > 120 || !ledger.ACCOUNT_TYPES.has(b.type)) {
          return send(res, 400, { error: 'Kodi, emri dhe tipi i llogarisë kërkohen' });
        }
        try {
          const r = db.prepare('INSERT INTO accounts(code,name,type,normal_side) VALUES(?,?,?,?)').run(b.code, b.name.trim(), b.type, ['asset', 'expense'].includes(b.type) ? 'debit' : 'credit');
          audit(user.username, 'account_created', b.code);
          return send(res, 201, { id: Number(r.lastInsertRowid) });
        } catch (error) {
          if (isSqliteError(error) && /UNIQUE/i.test(error.message)) return send(res, 409, { error: 'Kodi i llogarisë ekziston' });
          throw error;
        }
      }
      if (req.method === 'POST' && route === '/api/accounting/journals') {
        if (!ACCOUNTING_ROLES.has(user.role)) return send(res, 403, { error: 'Kërkohet leje kontabël' });
        try {
          const body = await readBody(req);
          return send(res, 201, ledger.createEntry(db, { date: body.date, description: body.description, lines: body.lines, source: 'manual', sourceId: null }, user.username, audit));
        } catch (error) {
          if (isSqliteError(error)) throw error;
          return send(res, 400, { error: error.message });
        }
      }
      if (req.method === 'GET' && route === '/api/accounting/trial-balance') {
        try { return send(res, 200, ledger.trialBalance(db, url.searchParams.get('from'), url.searchParams.get('to'))); }
        catch (error) { if (isSqliteError(error)) throw error; return send(res, 400, { error: error.message }); }
      }
      if (req.method === 'GET' && route === '/api/accounting/profit-loss') {
        try { return send(res, 200, ledger.profitAndLoss(db, url.searchParams.get('from'), url.searchParams.get('to'))); }
        catch (error) { if (isSqliteError(error)) throw error; return send(res, 400, { error: error.message }); }
      }
      if (req.method === 'GET' && route === '/api/accounting/journals') {
        return send(res, 200, db.prepare('SELECT e.id,e.entry_number,e.entry_date,e.description,e.source,e.reverses_entry_id,e.created_by,e.created_at,COALESCE(SUM(l.debit_cents),0) total_cents FROM ledger_entries e JOIN ledger_lines l ON l.entry_id=e.id GROUP BY e.id ORDER BY e.entry_date DESC,e.id DESC LIMIT 500').all());
      }
      if (req.method === 'POST' && route.startsWith('/api/accounting/journals/') && route.endsWith('/reverse') && /^\d+$/.test(route.split('/')[4])) {
        if (!ACCOUNTING_ROLES.has(user.role)) return send(res, 403, { error: 'Kërkohet leje kontabël' });
        try {
          const b = await readBody(req);
          return send(res, 201, ledger.reverseEntry(db, Number(route.split('/')[4]), user.username, audit, typeof b.date === 'string' ? b.date : undefined));
        } catch (error) {
          if (isSqliteError(error)) throw error;
          return send(res, 400, { error: error.message });
        }
      }
      if (req.method === 'GET' && route === '/api/accounting/periods') {
        return send(res, 200, db.prepare('SELECT * FROM financial_periods ORDER BY starts_on DESC').all());
      }
      if (req.method === 'POST' && route === '/api/accounting/periods') {
        if (user.role !== 'Owner Administrator') return send(res, 403, { error: 'Kërkohet roli pronar' });
        const b = await readBody(req);
        if (typeof b.name !== 'string' || !b.name.trim() || b.name.length > 120 || !ledger.dateOk(b.startsOn) || !ledger.dateOk(b.endsOn) || b.startsOn > b.endsOn) {
          return send(res, 400, { error: 'Periudha nuk është valide' });
        }
        const overlap = db.prepare('SELECT id,name FROM financial_periods WHERE starts_on<=? AND ends_on>=? LIMIT 1').get(b.endsOn, b.startsOn);
        if (overlap) return send(res, 409, { error: `Periudha mbivendoset me: ${overlap.name}` });
        try {
          const r = db.prepare('INSERT INTO financial_periods(name,starts_on,ends_on) VALUES(?,?,?)').run(b.name.trim(), b.startsOn, b.endsOn);
          audit(user.username, 'financial_period_created', b.name.trim());
          return send(res, 201, { id: Number(r.lastInsertRowid) });
        } catch (error) {
          if (isSqliteError(error) && /UNIQUE/i.test(error.message)) return send(res, 409, { error: 'Emri i periudhës ekziston' });
          throw error;
        }
      }
      if (req.method === 'PATCH' && route.startsWith('/api/accounting/periods/') && /^\d+$/.test(route.split('/')[4])) {
        if (user.role !== 'Owner Administrator') return send(res, 403, { error: 'Kërkohet roli pronar' });
        const id = Number(route.split('/')[4]);
        const b = await readBody(req);
        if (typeof b.locked !== 'boolean') return send(res, 400, { error: 'Statusi kërkohet' });
        const result = db.prepare('UPDATE financial_periods SET status=? WHERE id=?').run(b.locked ? 'locked' : 'open', id);
        if (!result.changes) return send(res, 404, { error: 'Periudha nuk u gjet' });
        audit(user.username, b.locked ? 'financial_period_locked' : 'financial_period_unlocked', String(id));
        return send(res, 200, { ok: true });
      }
      if (req.method === 'GET' && route === '/api/imports') {
        if (user.role !== 'Owner Administrator') return send(res, 403, { error: 'Kërkohet roli pronar' });
        return send(res, 200, db.prepare('SELECT id,source_name,category,source_sha256,status,manifest_json,created_at FROM import_jobs ORDER BY id DESC LIMIT 100').all());
      }
      if (req.method === 'POST' && route === '/api/imports/preview') {
        if (user.role !== 'Owner Administrator') return send(res, 403, { error: 'Kërkohet roli pronar' });
        const b = await readBody(req);
        if (typeof b.sourceName !== 'string' || !b.sourceName.trim() || b.sourceName.length > 120 || typeof b.category !== 'string' || typeof b.csv !== 'string') {
          return send(res, 400, { error: 'Burimi, kategoria dhe përmbajtja CSV kërkohen' });
        }
        if (Buffer.byteLength(b.csv, 'utf8') > MAX_BYTES) return send(res, 413, { error: 'CSV tejkalon kufirin 10 MB' });
        let parsed, prepared;
        try {
          parsed = parseCsv(b.csv);
          if (!parsed.records.length) return send(res, 400, { error: 'CSV duhet të përmbajë së paku një rresht të dhënash' });
          prepared = prepareRows(b.category, parsed.records, db);
        } catch (error) { return send(res, 400, { error: error.message }); }
        const digest = crypto.createHash('sha256').update(b.csv, 'utf8').digest('hex');
        const already = db.prepare("SELECT id FROM import_jobs WHERE source_sha256=? AND category=? AND status='imported'").get(digest, b.category);
        if (already) return send(res, 409, { error: 'Ky eksport është importuar më parë', jobId: already.id });
        const summary = { sourceSha256: digest, category: b.category, totalRows: parsed.records.length, ready: prepared.prepared.length, duplicates: prepared.duplicates.length, errors: prepared.errors.length, columns: parsed.headers, sourceReadOnly: true, warning: 'Skedari burimor nuk ruhet dhe nuk ndryshohet. Vetëm rreshtat validë të fazës së përgatitjes ruhen për konfirmim.' };
        let jobId;
        db.exec('BEGIN IMMEDIATE');
        try {
          const job = db.prepare('INSERT INTO import_jobs(source_name,category,source_sha256,status,manifest_json) VALUES(?,?,?,?,?)').run(b.sourceName.trim(), b.category, digest, 'previewed', JSON.stringify(summary));
          jobId = Number(job.lastInsertRowid);
          const insert = db.prepare('INSERT INTO import_staging(job_id,row_number,payload_json,status,message) VALUES(?,?,?,?,?)');
          for (const r of prepared.prepared) insert.run(jobId, r.rowNumber, JSON.stringify(r.item), 'ready', '');
          for (const r of prepared.duplicates) insert.run(jobId, r.rowNumber, null, 'duplicate', r.reason);
          for (const r of prepared.errors) insert.run(jobId, r.rowNumber, null, 'error', r.reason);
          audit(user.username, 'import_preview_created', `${b.category}:${digest}`);
          db.exec('COMMIT');
        } catch (error) {
          db.exec('ROLLBACK');
          throw error;
        }
        return send(res, 201, { id: jobId, summary, duplicates: prepared.duplicates, errors: prepared.errors });
      }
      if (req.method === 'POST' && route.startsWith('/api/imports/') && route.endsWith('/commit') && /^\d+$/.test(route.split('/')[3])) {
        if (user.role !== 'Owner Administrator') return send(res, 403, { error: 'Kërkohet roli pronar' });
        const id = Number(route.split('/')[3]);
        const b = await readBody(req);
        db.exec('BEGIN IMMEDIATE');
        try {
          const job = db.prepare('SELECT * FROM import_jobs WHERE id=?').get(id);
          if (!job) throw bad('Importi nuk u gjet', 404);
          if (job.status !== 'previewed') throw bad('Ky import nuk është më në gjendje për konfirmim', 409);
          if (b.sourceSha256 !== job.source_sha256) throw bad('Hash-i i konfirmimit nuk përputhet', 409);
          const rows = db.prepare("SELECT * FROM import_staging WHERE job_id=? AND status='ready' ORDER BY row_number").all(id);
          let imported = 0, conflicts = 0;
          for (const row of rows) {
            const item = JSON.parse(row.payload_json);
            let result, key;
            if (job.category === 'products') {
              const exists = db.prepare('SELECT id FROM products WHERE lower(sku)=lower(?) OR (? IS NOT NULL AND barcode=?)').get(item.sku, item.barcode, item.barcode);
              if (exists) {
                db.prepare("UPDATE import_staging SET status='conflict',payload_json=NULL,message='SKU ose barkodi u shtua pas parapamjes' WHERE id=?").run(row.id);
                conflicts++;
                continue;
              }
              result = db.prepare('INSERT OR IGNORE INTO products(sku,name,barcode,price_cents,stock) VALUES(?,?,?,?,?)').run(item.sku, item.name, item.barcode, item.priceCents, item.stock);
              key = item.sku;
            } else if (job.category === 'customers' || job.category === 'suppliers') {
              const table = job.category;
              const exists = item.taxNumber ? db.prepare(`SELECT id FROM ${table} WHERE lower(tax_number)=lower(?)`).get(item.taxNumber) : db.prepare(`SELECT id FROM ${table} WHERE lower(name)=lower(?) AND coalesce(lower(email),'')=lower(?)`).get(item.name, item.email || '');
              if (exists) {
                db.prepare("UPDATE import_staging SET status='conflict',payload_json=NULL,message='Regjistrimi u shtua pas parapamjes' WHERE id=?").run(row.id);
                conflicts++;
                continue;
              }
              result = db.prepare(`INSERT OR IGNORE INTO ${table}(name,tax_number,email,phone) VALUES(?,?,?,?)`).run(item.name, item.taxNumber, item.email, item.phone);
              key = item.taxNumber || item.name;
            } else throw bad('Kategoria e importit nuk mbështetet');
            const targetId = Number(result.lastInsertRowid);
            if (result.changes) {
              db.prepare("UPDATE import_staging SET status='imported',payload_json=NULL WHERE id=?").run(row.id);
              db.prepare('INSERT INTO import_mappings(job_id,source_row,category,source_key,target_id) VALUES(?,?,?,?,?)').run(id, row.row_number, job.category, String(key), targetId);
              imported++;
            } else {
              db.prepare("UPDATE import_staging SET status='conflict',payload_json=NULL,message='Konflikt me të dhëna të shtuara pas preview' WHERE id=?").run(row.id);
              conflicts++;
            }
          }
          const manifest = JSON.parse(job.manifest_json);
          manifest.imported = imported;
          manifest.conflicts = conflicts;
          manifest.completedAt = new Date().toISOString();
          db.prepare("UPDATE import_jobs SET status='imported',manifest_json=? WHERE id=?").run(JSON.stringify(manifest), id);
          audit(user.username, 'import_committed', `${job.category}:${id}: imported=${imported}, conflicts=${conflicts}`);
          db.exec('COMMIT');
          return send(res, 200, { jobId: id, imported, conflicts, summary: manifest });
        } catch (error) {
          db.exec('ROLLBACK');
          if (isSqliteError(error)) throw error;
          return send(res, error.statusCode || 400, { error: error.message });
        }
      }
      if (req.method === 'GET' && route === '/api/migrations') {
        return send(res, 200, db.prepare('SELECT id,source_name,status,manifest_json,created_at FROM migration_jobs ORDER BY id DESC').all());
      }
      if (req.method === 'POST' && route === '/api/migrations/inspect') {
        if (user.role !== 'Owner Administrator') return send(res, 403, { error: 'Kërkohet roli pronar' });
        const b = await readBody(req);
        if (typeof b.sourceName !== 'string' || !b.sourceName.trim() || !Array.isArray(b.files)) return send(res, 400, { error: 'Jepni emrin e burimit dhe listën e skedarëve të eksportuar me leje' });
        const manifest = {
          mode: 'read-only-inspection',
          files: b.files.slice(0, 500).map(f => ({ name: String(f && f.name || ''), size: Number(f && f.size) || 0, sha256: String(f && f.sha256 || ''), category: f && f.category || 'unclassified' })),
          note: 'Inspektim i manifestit të dhënë nga administratori. Nuk skanohet sistemi dhe nuk lexohet baza origjinale.'
        };
        const r = db.prepare('INSERT INTO migration_jobs(source_name,status,manifest_json) VALUES(?,?,?)').run(b.sourceName.trim(), 'inspection_only', JSON.stringify(manifest));
        audit(user.username, 'migration_manifest_created', b.sourceName.trim());
        return send(res, 201, { id: Number(r.lastInsertRowid), manifest });
      }
      if (req.method === 'GET' && route === '/api/audit') {
        return send(res, 200, db.prepare('SELECT actor,action,details,created_at FROM audit_events ORDER BY id DESC LIMIT 100').all());
      }
      return send(res, 404, { error: 'Endpoint nuk u gjet' });
    }

    if (!['GET', 'HEAD'].includes(req.method)) return send(res, 405, { error: 'Method not allowed' });
    const file = route === '/' ? 'index.html' : route.slice(1);
    const full = path.resolve(publicDir, file);
    if (full !== publicDir && !full.startsWith(publicDir + path.sep)) return send(res, 403, { error: 'Forbidden' });
    if (!fs.existsSync(full) || !fs.statSync(full).isFile()) return send(res, 404, { error: 'Not found' });
    res.writeHead(200, { 'content-type': MIME[path.extname(full).toLowerCase()] || 'application/octet-stream', 'cache-control': 'no-store' });
    if (req.method === 'HEAD') return res.end();
    fs.createReadStream(full).pipe(res);
  } catch (error) {
    if (res.headersSent) return res.end();
    if (error.statusCode) return send(res, error.statusCode, { error: error.statusCode === 413 ? 'Kërkesa tejkalon kufirin e lejuar' : error.message });
    console.error(new Date().toISOString(), req.method, req.url, error);
    return send(res, 500, { error: 'Gabim i brendshëm' });
  }
});

if (require.main === module) {
  const host = process.env.HOST || '127.0.0.1';
  server.listen(Number(process.env.PORT || 3000), host, () => console.log(`SharriCore API listening on ${host}:${process.env.PORT || 3000}`));
}

module.exports = { server, db, hashPassword, verifyPassword, businessDate };
