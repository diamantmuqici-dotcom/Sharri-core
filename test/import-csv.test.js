const { test } = require('node:test');
const assert = require('node:assert/strict');
const { parseCsv, priceToCents } = require('../src/imports/csv');

test('CSV parser preserves quoted commas, quotes, UTF-8 and embedded newlines', () => {
  const parsed = parseCsv('\uFEFFsku,name\r\nA-1,"Kafe, ""Sharri""\nPremium"\r\n');
  assert.deepEqual(parsed.headers, ['sku', 'name']);
  assert.equal(parsed.records[0].values.name, 'Kafe, "Sharri"\nPremium');
  assert.equal(parsed.records[0].rowNumber, 2);
});

test('CSV parser rejects malformed and duplicate headers', () => {
  assert.throws(() => parseCsv('sku,name\nA,"unterminated'), /unterminated/);
  assert.throws(() => parseCsv('sku,sku\nA,B'), /duplicate/);
  assert.throws(() => parseCsv('sku,name\nA,"x"z'), /after quote/);
});

test('money parser converts decimal and thousands formats to integer cents', () => {
  assert.equal(priceToCents('2,50'), 250);
  assert.equal(priceToCents('1.234,56'), 123456);
  assert.equal(priceToCents('1,234.56'), 123456);
  assert.equal(priceToCents('0'), 0);
  assert.throws(() => priceToCents('2,567'), /paqartë/);
  assert.throws(() => priceToCents('-2.00'), /jo-negativ/);
});
