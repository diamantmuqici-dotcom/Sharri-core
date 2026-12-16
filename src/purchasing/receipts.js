'use strict';
const ledger = require('../accounting/ledger');
const stock = require('../inventory/stock');

function bad(message, statusCode = 400) {
  const error = Error(message);
  error.statusCode = statusCode;
  return error;
}

function migrate(db) {
  db.exec(`
    CREATE TABLE IF NOT EXISTS goods_receipts(
      id INTEGER PRIMARY KEY,document_no TEXT NOT NULL UNIQUE,
      supplier_id INTEGER REFERENCES suppliers(id),received_on TEXT NOT NULL,
      status TEXT NOT NULL CHECK(status='received'),
      total_cents INTEGER NOT NULL CHECK(total_cents>0),
      ledger_entry_id INTEGER NOT NULL REFERENCES ledger_entries(id),
      created_by TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS goods_receipt_lines(
      id INTEGER PRIMARY KEY,receipt_id INTEGER NOT NULL REFERENCES goods_receipts(id),
      product_id INTEGER NOT NULL REFERENCES products(id),
      quantity INTEGER NOT NULL CHECK(quantity>0),
      unit_cost_cents INTEGER NOT NULL CHECK(unit_cost_cents>=0),
      line_total_cents INTEGER NOT NULL CHECK(line_total_cents>=0)
    );
    CREATE INDEX IF NOT EXISTS idx_goods_receipt_date ON goods_receipts(received_on,id);
  `);
}

function receive(db, input, actor, audit = () => {}) {
  if (!input || typeof input.documentNo !== 'string' || !input.documentNo.trim() || input.documentNo.length > 80 ||
      !ledger.dateOk(input.receivedOn) || !Array.isArray(input.lines) || input.lines.length < 1 || input.lines.length > 500) {
    throw bad('Document number, date and receipt lines are required');
  }
  const documentNo = input.documentNo.trim();
  if (input.supplierId != null && (!Number.isSafeInteger(input.supplierId) || !db.prepare('SELECT id FROM suppliers WHERE id=?').get(input.supplierId))) {
    throw bad('Supplier not found');
  }
  if (db.prepare('SELECT id FROM goods_receipts WHERE document_no=?').get(documentNo)) {
    const error = bad('Goods receipt number already exists', 409);
    error.code = 'DUPLICATE_DOCUMENT';
    throw error;
  }
  const items = input.lines.map((line, i) => {
    if (!line || !Number.isSafeInteger(line.productId) || line.productId < 1 || !Number.isSafeInteger(line.quantity) || line.quantity < 1 ||
        !Number.isSafeInteger(line.unitCostCents) || line.unitCostCents < 0) throw bad(`Invalid receipt line ${i + 1}`);
    if (!db.prepare('SELECT id FROM products WHERE id=?').get(line.productId)) throw bad(`Product on line ${i + 1} not found`);
    const lineTotal = line.quantity * line.unitCostCents;
    if (!Number.isSafeInteger(lineTotal)) throw bad('Receipt amount exceeds safe integer range');
    return { ...line, lineTotal };
  });
  const total = items.reduce((n, x) => n + x.lineTotal, 0);
  if (!Number.isSafeInteger(total) || total <= 0) throw bad('Receipt total must be positive and within range');
  const inventory = db.prepare("SELECT id FROM accounts WHERE code='1200'").get().id;
  const grni = db.prepare("SELECT id FROM accounts WHERE code='2050'").get().id;
  db.exec('BEGIN IMMEDIATE');
  try {
    if (db.prepare('SELECT id FROM goods_receipts WHERE document_no=?').get(documentNo)) {
      const error = bad('Goods receipt number already exists', 409);
      error.code = 'DUPLICATE_DOCUMENT';
      throw error;
    }
    const lines = items.map(x => ({ accountId: inventory, debitCents: x.lineTotal, description: `Product ${x.productId}` }));
    lines.push({ accountId: grni, creditCents: total, description: 'Goods received not invoiced' });
    const posted = ledger.createEntryInTransaction(db, {
      date: input.receivedOn, description: `Goods receipt ${documentNo}`,
      source: 'goods_receipt', sourceId: documentNo, lines
    }, actor, audit);
    const result = db.prepare("INSERT INTO goods_receipts(document_no,supplier_id,received_on,status,total_cents,ledger_entry_id,created_by) VALUES(?,?,?,'received',?,?,?)")
      .run(documentNo, input.supplierId || null, input.receivedOn, total, posted.id, actor);
    const lineInsert = db.prepare('INSERT INTO goods_receipt_lines(receipt_id,product_id,quantity,unit_cost_cents,line_total_cents) VALUES(?,?,?,?,?)');
    for (const item of items) {
      lineInsert.run(result.lastInsertRowid, item.productId, item.quantity, item.unitCostCents, item.lineTotal);
      const product = db.prepare('SELECT id,stock,cost_cents FROM products WHERE id=?').get(item.productId);
      const newStock = product.stock + item.quantity;
      const numerator = BigInt(product.stock) * BigInt(product.cost_cents) + BigInt(item.quantity) * BigInt(item.unitCostCents);
      const divisor = BigInt(newStock);
      const average = Number((numerator + divisor / 2n) / divisor);
      if (!Number.isSafeInteger(average)) throw bad('Weighted average cost exceeds safe integer range');
      db.prepare('UPDATE products SET stock=?, cost_cents=? WHERE id=?').run(newStock, average, item.productId);
      stock.record(db, item.productId, item.quantity, `Goods receipt ${documentNo}`, actor, 'goods_receipt', documentNo);
    }
    audit(actor, 'goods_receipt_posted', `${documentNo}; total_cents=${total}`);
    db.exec('COMMIT');
    return { id: Number(result.lastInsertRowid), documentNo, totalCents: total, ledgerEntryId: posted.id, status: 'received' };
  } catch (error) {
    db.exec('ROLLBACK');
    throw error;
  }
}

function list(db, limit = 100, offset = 0) {
  if (!Number.isSafeInteger(limit) || !Number.isSafeInteger(offset) || limit < 1 || offset < 0) throw bad('Invalid pagination parameters');
  return db.prepare('SELECT r.id,r.document_no,r.supplier_id,s.name supplier_name,r.received_on,r.status,r.total_cents,r.ledger_entry_id,r.created_by,r.created_at FROM goods_receipts r LEFT JOIN suppliers s ON s.id=r.supplier_id ORDER BY r.received_on DESC,r.id DESC LIMIT ? OFFSET ?').all(Math.min(limit, 500), offset);
}

module.exports = { migrate, receive, list };
