'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const http = require('node:http');

test('hardened API: costing, idempotency, reversal rules, period locks, validation', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sc-hardening-'));
  process.env.SHARRICORE_DATA_DIR = dir;
  const { server, db, businessDate } = require('../src/server');
  const { businessDayRangeUtc } = require('../src/lib/time');
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  const base = `http://127.0.0.1:${port}`;
  const api = (route, method = 'GET', body, token, extraHeaders = {}) => fetch(base + route, {
    method,
    headers: {
      'content-type': 'application/json',
      ...(token ? { authorization: `Bearer ${token}` } : {}),
      ...extraHeaders
    },
    body: body === undefined ? undefined : (typeof body === 'string' ? body : JSON.stringify(body))
  });
  try {
    let response = await api('/api/setup/enroll', 'POST', { fullName: 'Owner Hardening', username: 'Owner', password: 'hardening-owner-password-1' });
    assert.equal(response.status, 201);
    response = await api('/api/login', 'POST', { username: 'owner', password: 'hardening-owner-password-1' });
    assert.equal(response.status, 200, 'login is case-insensitive on username');
    const token = (await response.json()).token;
    const auth = { authorization: `Bearer ${token}` };

    // Content-Type and Origin gates.
    response = await fetch(base + '/api/setup/status', { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}' });
    assert.equal(response.status, 401, 'unknown API route still requires auth');
    response = await fetch(base + '/api/login', { method: 'POST', headers: { 'content-type': 'text/plain' }, body: JSON.stringify({ username: 'x', password: 'y' }) });
    assert.equal(response.status, 415);
    response = await api('/api/products', 'POST', { sku: 'EVIL', name: 'x', priceCents: 1, stock: 0 }, token, { origin: 'http://evil.example' });
    assert.equal(response.status, 403);

    // Product with cost: opening stock movement and opening journal.
    response = await api('/api/products', 'POST', { sku: 'KAFE', name: 'Kafe', barcode: '3900000000001', priceCents: 1250, costCents: 1000, stock: 5 }, token);
    assert.equal(response.status, 201);
    const productId = (await response.json()).id;
    assert.equal(db.prepare('SELECT count(*) n FROM stock_movements WHERE source=\'opening\'').get().n, 1);
    let trial = await api('/api/accounting/trial-balance', 'GET', undefined, token).then(r => r.json());
    assert.equal(trial.find(x => x.code === '1200').balance_cents, 5000);
    assert.equal(trial.find(x => x.code === '3000').balance_cents, -5000);

    // Duplicate lines merge; COGS and inventory credit post; idempotent replay.
    const saleBody = { items: [{ productId, quantity: 1 }, { productId, quantity: 1 }] };
    response = await api('/api/sales', 'POST', saleBody, token, { 'idempotency-key': 'sale-key-00000001' });
    assert.equal(response.status, 201);
    const sale = await response.json();
    assert.equal(sale.totalCents, 2500);
    const replay = await api('/api/sales', 'POST', saleBody, token, { 'idempotency-key': 'sale-key-00000001' });
    assert.equal(replay.status, 201);
    assert.equal((await replay.json()).receipt, sale.receipt);
    assert.equal(db.prepare('SELECT stock FROM products WHERE id=?').get(productId).stock, 3);
    assert.equal(db.prepare('SELECT sum(quantity) q FROM sale_items WHERE sale_id=?').get(sale.saleId).q, 2);
    trial = await api('/api/accounting/trial-balance', 'GET', undefined, token).then(r => r.json());
    assert.equal(trial.find(x => x.code === '1000').balance_cents, 2500);
    assert.equal(trial.find(x => x.code === '4000').balance_cents, -2500);
    assert.equal(trial.find(x => x.code === '5000').balance_cents, 2000);
    assert.equal(trial.find(x => x.code === '1200').balance_cents, 3000);
    const debitTotal = trial.reduce((n, x) => n + x.debit_cents, 0);
    const creditTotal = trial.reduce((n, x) => n + x.credit_cents, 0);
    assert.equal(debitTotal, creditTotal);

    // Manual journal can be reversed via HTTP; system entries cannot.
    const accounts = await api('/api/accounting/accounts', 'GET', undefined, token).then(r => r.json());
    const cash = accounts.find(x => x.code === '1000').id;
    const revenue = accounts.find(x => x.code === '4000').id;
    const today = businessDate(new Date());
    response = await api('/api/accounting/journals', 'POST', { date: today, description: 'Manual test entry', lines: [{ accountId: cash, debitCents: 400 }, { accountId: revenue, creditCents: 400 }] }, token);
    assert.equal(response.status, 201);
    const manualId = (await response.json()).id;
    response = await api(`/api/accounting/journals/${manualId}/reverse`, 'POST', {}, token);
    assert.equal(response.status, 201);
    const journals = await api('/api/accounting/journals', 'GET', undefined, token).then(r => r.json());
    const posEntry = journals.find(j => j.source === 'pos_sale');
    assert.ok(posEntry);
    response = await api(`/api/accounting/journals/${posEntry.id}/reverse`, 'POST', {}, token);
    assert.equal(response.status, 400);

    // Receipts pagination validation and weighted-average cost.
    response = await api('/api/purchasing/receipts?limit=abc', 'GET', undefined, token);
    assert.equal(response.status, 400);
    response = await api('/api/purchasing/receipts', 'POST', { documentNo: 'GR-COST-1', receivedOn: today, lines: [{ productId, quantity: 4, unitCostCents: 2000 }] }, token);
    assert.equal(response.status, 201);
    const product = db.prepare('SELECT stock,cost_cents FROM products WHERE id=?').get(productId);
    assert.equal(product.stock, 7);
    assert.equal(product.cost_cents, 1571);

    // Period overlap rejection, period lock via PATCH, lock enforcement.
    response = await api('/api/accounting/periods', 'POST', { name: 'Test horizon', startsOn: '2000-01-01', endsOn: '2099-12-31' }, token);
    assert.equal(response.status, 201);
    const periodId = (await response.json()).id;
    response = await api('/api/accounting/periods', 'POST', { name: 'Overlap', startsOn: '2026-01-01', endsOn: '2030-01-01' }, token);
    assert.equal(response.status, 409);
    response = await api(`/api/accounting/periods/${periodId}`, 'PATCH', { locked: true }, token);
    assert.equal(response.status, 200);
    response = await api('/api/accounting/journals', 'POST', { date: today, description: 'Blocked by lock', lines: [{ accountId: cash, debitCents: 1 }, { accountId: revenue, creditCents: 1 }] }, token);
    assert.equal(response.status, 400);
    response = await api(`/api/accounting/periods/${periodId}`, 'PATCH', { locked: false }, token);
    assert.equal(response.status, 200);

    // Multi-byte JSON body split across TCP chunks survives intact.
    const splitName = 'Kafe Ëndrra ' + '😀'.repeat(50);
    const payload = Buffer.from(JSON.stringify({ sku: 'SPLIT', name: splitName, priceCents: 100, stock: 0 }), 'utf8');
    const splitAt = payload.indexOf(Buffer.from('😀')) + 2;
    const splitStatus = await new Promise((resolve, reject) => {
      const req = http.request({ host: '127.0.0.1', port, path: '/api/products', method: 'POST', headers: { 'content-type': 'application/json', authorization: `Bearer ${token}`, 'content-length': payload.length } }, res => { res.resume(); res.on('end', () => resolve(res.statusCode)); });
      req.on('error', reject);
      req.write(payload.subarray(0, splitAt));
      setTimeout(() => { req.end(payload.subarray(splitAt)); }, 20);
    });
    assert.equal(splitStatus, 201);
    assert.equal(db.prepare('SELECT name FROM products WHERE sku=?').get('SPLIT').name, splitName);

    // Business day range is local (CEST = UTC+2 in July).
    const range = businessDayRangeUtc(new Date('2026-07-01T12:00:00Z'), 'Europe/Belgrade');
    assert.equal(range.start, '2026-06-30 22:00:00');
    assert.equal(range.end, '2026-07-01 22:00:00');
    assert.ok(auth);
  } finally {
    server.close();
    db.close();
    fs.rmSync(dir, { recursive: true, force: true });
  }
});
