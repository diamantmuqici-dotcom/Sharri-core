'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { DatabaseSync } = require('node:sqlite');
const ledger = require('../src/accounting/ledger');

test('ledger seeds chart idempotently, posts balanced cents, reports and reverses immutably', () => {
  const db = new DatabaseSync(':memory:');
  try {
    db.exec('PRAGMA foreign_keys=ON'); ledger.migrate(db); ledger.migrate(db);
    const cash = db.prepare("SELECT id FROM accounts WHERE code='1000'").get().id;
    const income = db.prepare("SELECT id FROM accounts WHERE code='4000'").get().id;
    assert.equal(db.prepare('SELECT count(*) n FROM accounts').get().n,15);
    assert.throws(()=>ledger.createEntry(db,{date:'2026-01-01',description:'bad',lines:[{accountId:cash,debitCents:100},{accountId:income,creditCents:99}]},'tester'),/not balanced/);
    const posted=ledger.createEntry(db,{date:'2026-01-01',description:'Cash sale',lines:[{accountId:cash,debitCents:12345},{accountId:income,creditCents:12345}]},'tester');
    assert.equal(posted.totalCents,12345);
    assert.equal(ledger.profitAndLoss(db,'2026-01-01','2026-01-31').incomeCents,12345);
    assert.equal(ledger.trialBalance(db)[0].debit_cents,12345);
    assert.throws(()=>db.prepare('DELETE FROM ledger_lines WHERE entry_id=?').run(posted.id),/cannot be deleted/);
    const reversed=ledger.reverseEntry(db,posted.id,'tester');
    assert.equal(db.prepare('SELECT reverses_entry_id FROM ledger_entries WHERE id=?').get(reversed.id).reverses_entry_id,posted.id);
    assert.equal(ledger.profitAndLoss(db,'2026-01-01','2026-12-31').netProfitCents,0);
    assert.throws(()=>ledger.reverseEntry(db,posted.id,'tester'),/already been reversed/);
    db.prepare("INSERT INTO financial_periods(name,starts_on,ends_on,status) VALUES('Closed','2026-01-01','2026-12-31','locked')").run();
    assert.throws(()=>ledger.createEntry(db,{date:'2026-06-01',description:'closed',lines:[{accountId:cash,debitCents:1},{accountId:income,creditCents:1}]},'tester'),/locked/);
    assert.throws(()=>ledger.trialBalance(db,'2026-02-30','2026-03-01'),/date range/);
  } finally { db.close(); }
});
