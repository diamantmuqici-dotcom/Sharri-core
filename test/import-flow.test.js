const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');

test('authorized CSV import previews safely, hashes source, commits once and keeps mappings', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sc-import-test-'));
  process.env.SHARRICORE_DATA_DIR = dir;
  const { server, db } = require('../src/server');
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const base = `http://127.0.0.1:${server.address().port}`;
  const json = (url, method, body, token) => fetch(base + url, { method, headers: { 'content-type': 'application/json', ...(token ? { authorization: `Bearer ${token}` } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) });
  try {
    let response = await json('/api/setup/enroll', 'POST', { fullName: 'Owner Import Test', username: 'owner', password: 'test-only-owner-password-999' });
    assert.equal(response.status, 201);
    response = await json('/api/login', 'POST', { username: 'owner', password: 'test-only-owner-password-999' });
    const { token } = await response.json();
    const csv = 'sku,name,barcode,price,stock\nKOD-1,"Kafe, Arabica",3900000000001,"2,50",4\n';

    response = await json('/api/imports/preview', 'POST', { sourceName: 'RiKont authorized CSV sample', category: 'products', csv }, token);
    assert.equal(response.status, 201);
    const preview = await response.json();
    assert.equal(preview.summary.ready, 1);
    assert.equal(preview.summary.sourceSha256, crypto.createHash('sha256').update(csv, 'utf8').digest('hex'));
    assert.equal(preview.summary.sourceReadOnly, true);
    assert.equal(db.prepare('SELECT count(*) n FROM products').get().n, 0, 'preview must not import records');

    response = await json(`/api/imports/${preview.id}/commit`, 'POST', { sourceSha256: 'tampered' }, token);
    assert.equal(response.status, 409, 'commit requires the exact preview source hash');
    response = await json(`/api/imports/${preview.id}/commit`, 'POST', { sourceSha256: preview.summary.sourceSha256 }, token);
    assert.equal(response.status, 200);
    const committed = await response.json();
    assert.equal(committed.imported, 1);
    const product = db.prepare('SELECT sku,name,barcode,price_cents,stock FROM products').get();
    assert.equal(product.name, 'Kafe, Arabica');
    assert.equal(product.price_cents, 250);
    assert.equal(product.stock, 4);
    assert.equal(db.prepare('SELECT count(*) n FROM import_mappings').get().n, 1);

    response = await json(`/api/imports/${preview.id}/commit`, 'POST', { sourceSha256: preview.summary.sourceSha256 }, token);
    assert.equal(response.status, 409, 'job cannot be committed twice');
    response = await json('/api/imports/preview', 'POST', { sourceName: 'same source again', category: 'products', csv }, token);
    assert.equal(response.status, 409, 'already imported content is idempotently rejected');

    response = await json('/api/imports/preview', 'POST', { sourceName: 'Bad rows', category: 'products', csv: 'sku,name,price,stock\n,Missing code,2.00,4\n' }, token);
    assert.equal(response.status, 201);
    const invalid = await response.json();
    assert.equal(invalid.summary.ready, 0);
    assert.equal(invalid.summary.errors, 1);
    response = await json(`/api/imports/${invalid.id}/commit`, 'POST', { sourceSha256: invalid.summary.sourceSha256 }, token);
    assert.equal(response.status, 200);
    assert.equal(db.prepare('SELECT count(*) n FROM products').get().n, 1, 'invalid preview imports no products');

    const customerCsv = 'name,tax_number,email,phone\nKlienti Test,123456789,test@example.org,+38344111222\n';
    response = await json('/api/imports/preview', 'POST', { sourceName: 'authorized customer export', category: 'customers', csv: customerCsv }, token);
    assert.equal(response.status, 201);
    const customerPreview = await response.json();
    response = await json(`/api/imports/${customerPreview.id}/commit`, 'POST', { sourceSha256: customerPreview.summary.sourceSha256 }, token);
    assert.equal(response.status, 200);
    assert.equal((await response.json()).imported, 1);
    assert.equal(db.prepare('SELECT name FROM customers').get().name, 'Klienti Test');
  } finally {
    server.close(); db.close(); fs.rmSync(dir, { recursive: true, force: true });
  }
});
