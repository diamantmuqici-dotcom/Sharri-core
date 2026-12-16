'use strict';

const { businessDate } = require('../lib/time');
const ACCOUNT_TYPES = new Set(['asset', 'liability', 'equity', 'income', 'expense']);
const MAX_CENTS = Number.MAX_SAFE_INTEGER;

function migrate(db) {
  db.exec(`
    CREATE TABLE IF NOT EXISTS financial_periods (
      id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
      starts_on TEXT NOT NULL, ends_on TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','locked')),
      CHECK(starts_on <= ends_on)
    );
    CREATE TABLE IF NOT EXISTS accounts (
      id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
      type TEXT NOT NULL CHECK(type IN ('asset','liability','equity','income','expense')),
      normal_side TEXT NOT NULL CHECK(normal_side IN ('debit','credit')),
      active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS ledger_entries (
      id INTEGER PRIMARY KEY, entry_number TEXT NOT NULL UNIQUE,
      entry_date TEXT NOT NULL, description TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'posted' CHECK(status IN ('posted')),
      source TEXT NOT NULL DEFAULT 'manual', source_id TEXT,
      reverses_entry_id INTEGER REFERENCES ledger_entries(id),
      created_by TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS ledger_lines (
      id INTEGER PRIMARY KEY, entry_id INTEGER NOT NULL REFERENCES ledger_entries(id),
      account_id INTEGER NOT NULL REFERENCES accounts(id), description TEXT NOT NULL DEFAULT '',
      debit_cents INTEGER NOT NULL DEFAULT 0 CHECK(debit_cents >= 0),
      credit_cents INTEGER NOT NULL DEFAULT 0 CHECK(credit_cents >= 0),
      CHECK ((debit_cents > 0 AND credit_cents = 0) OR (credit_cents > 0 AND debit_cents = 0))
    );
    CREATE INDEX IF NOT EXISTS idx_ledger_entry_date ON ledger_entries(entry_date, id);
    CREATE INDEX IF NOT EXISTS idx_ledger_lines_account ON ledger_lines(account_id, entry_id);
    CREATE UNIQUE INDEX IF NOT EXISTS idx_ledger_reverses_unique ON ledger_entries(reverses_entry_id) WHERE reverses_entry_id IS NOT NULL;
    CREATE TRIGGER IF NOT EXISTS ledger_lines_no_update_posted BEFORE UPDATE ON ledger_lines
      WHEN EXISTS (SELECT 1 FROM ledger_entries WHERE id=OLD.entry_id)
      BEGIN SELECT RAISE(ABORT, 'posted ledger lines are immutable'); END;
    CREATE TRIGGER IF NOT EXISTS ledger_lines_no_delete BEFORE DELETE ON ledger_lines
      BEGIN SELECT RAISE(ABORT, 'ledger history cannot be deleted'); END;
    CREATE TRIGGER IF NOT EXISTS ledger_entries_no_update BEFORE UPDATE ON ledger_entries
      BEGIN SELECT RAISE(ABORT, 'ledger history cannot be updated'); END;
    CREATE TRIGGER IF NOT EXISTS ledger_entries_no_delete BEFORE DELETE ON ledger_entries
      BEGIN SELECT RAISE(ABORT, 'ledger history cannot be deleted'); END;
  `);
  {
    const seed = db.prepare('INSERT OR IGNORE INTO accounts(code,name,type,normal_side) VALUES(?,?,?,?)');
    const chart = [
      ['1000', 'Cash', 'asset', 'debit'], ['1010', 'Bank', 'asset', 'debit'], ['1100', 'Accounts receivable', 'asset', 'debit'],
      ['1200', 'Inventory', 'asset', 'debit'], ['2000', 'Accounts payable', 'liability', 'credit'], ['2050', 'Goods received not invoiced', 'liability', 'credit'], ['2100', 'Tax payable', 'liability', 'credit'],
      ['3000', 'Owner equity', 'equity', 'credit'], ['3100', 'Retained earnings', 'equity', 'credit'],
      ['4000', 'Sales revenue', 'income', 'credit'], ['4100', 'Other income', 'income', 'credit'],
      ['5000', 'Cost of goods sold', 'expense', 'debit'], ['6000', 'Operating expenses', 'expense', 'debit'],
      ['6100', 'Payroll expense', 'expense', 'debit'], ['6200', 'Tax expense', 'expense', 'debit']
    ];
    for (const row of chart) seed.run(...row);
  }
}

function dateOk(value) {
  return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value) &&
    !Number.isNaN(Date.parse(`${value}T00:00:00Z`)) &&
    new Date(`${value}T00:00:00Z`).toISOString().slice(0, 10) === value;
}

function validateLines(db, lines) {
  if (!Array.isArray(lines) || lines.length < 2 || lines.length > 500) throw new Error('A journal entry requires 2–500 lines');
  let debits = 0, credits = 0;
  const normalized = lines.map((line, i) => {
    if (!line || typeof line !== 'object') throw new Error(`Invalid line ${i + 1}`);
    const accountId = Number(line.accountId);
    const debit = line.debitCents ?? 0, credit = line.creditCents ?? 0;
    if (!Number.isSafeInteger(accountId) || accountId < 1 || !Number.isSafeInteger(debit) || !Number.isSafeInteger(credit) || debit < 0 || credit < 0 || (debit === 0) === (credit === 0)) throw new Error(`Invalid debit/credit on line ${i + 1}`);
    if (typeof line.description !== 'undefined' && (typeof line.description !== 'string' || line.description.length > 500)) throw new Error(`Invalid line description on line ${i + 1}`);
    const account = db.prepare('SELECT id,active FROM accounts WHERE id=?').get(accountId);
    if (!account || !account.active) throw new Error(`Account ${accountId} is missing or inactive`);
    debits += debit; credits += credit;
    if (!Number.isSafeInteger(debits) || !Number.isSafeInteger(credits) || debits > MAX_CENTS || credits > MAX_CENTS) throw new Error('Journal total exceeds safe integer range');
    return { accountId, debit, credit, description: line.description || '' };
  });
  if (debits !== credits || debits === 0) throw new Error('Journal entry is not balanced');
  return { normalized, debits };
}

function assertOpenPeriod(db, date) {
  const locked = db.prepare("SELECT 1 FROM financial_periods WHERE status='locked' AND starts_on<=? AND ends_on>=? LIMIT 1").get(date, date);
  if (locked) throw new Error('Financial period is locked');
}

function createEntry(db, input, actor, audit = () => {}, inTransaction = false) {
  if (!input || !dateOk(input.date) || typeof input.description !== 'string' || !input.description.trim() || input.description.length > 500) throw new Error('Valid entry date and description are required');
  assertOpenPeriod(db, input.date);
  const { normalized, debits } = validateLines(db, input.lines);
  if (!inTransaction) db.exec('BEGIN IMMEDIATE');
  try {
    assertOpenPeriod(db, input.date);
    const entryNumber = `JE-${input.date.replaceAll('-', '')}-${Date.now().toString(36).toUpperCase()}-${Math.random().toString(36).slice(2, 6).toUpperCase()}`;
    const entry = db.prepare('INSERT INTO ledger_entries(entry_number,entry_date,description,source,source_id,reverses_entry_id,created_by) VALUES(?,?,?,?,?,?,?)')
      .run(entryNumber, input.date, input.description.trim(), input.source || 'manual', input.sourceId || null, input.reversesEntryId || null, actor);
    const lineInsert = db.prepare('INSERT INTO ledger_lines(entry_id,account_id,description,debit_cents,credit_cents) VALUES(?,?,?,?,?)');
    for (const line of normalized) lineInsert.run(entry.lastInsertRowid, line.accountId, line.description, line.debit, line.credit);
    audit(actor, 'ledger_entry_posted', `${entryNumber}; debit_cents=${debits}`);
    if (!inTransaction) db.exec('COMMIT');
    return { id: Number(entry.lastInsertRowid), entryNumber, totalCents: debits, status: 'posted' };
  } catch (error) {
    if (!inTransaction) db.exec('ROLLBACK');
    throw error;
  }
}

function reverseEntry(db, id, actor, audit = () => {}, reversalDate) {
  const entryId = Number(id);
  if (!Number.isSafeInteger(entryId) || entryId < 1) throw new Error('Ledger entry not found');
  const date = reversalDate === undefined || reversalDate === null || reversalDate === '' ? businessDate() : reversalDate;
  if (!dateOk(date)) throw new Error('Valid reversal date is required');
  db.exec('BEGIN IMMEDIATE');
  try {
    const entry = db.prepare('SELECT * FROM ledger_entries WHERE id=?').get(entryId);
    if (!entry) throw new Error('Ledger entry not found');
    if (entry.source !== 'manual') throw new Error('Only manual journal entries can be reversed; void the source document in its module');
    if (db.prepare('SELECT 1 FROM ledger_entries WHERE reverses_entry_id=?').get(entryId)) throw new Error('Ledger entry has already been reversed');
    const lines = db.prepare('SELECT account_id,description,debit_cents,credit_cents FROM ledger_lines WHERE entry_id=? ORDER BY id').all(entryId);
    const made = createEntry(db, {
      date: date,
      description: `Reversal of ${entry.entry_number}`,
      source: 'reversal',
      sourceId: String(entryId),
      reversesEntryId: entryId,
      lines: lines.map(x => ({ accountId: x.account_id, description: x.description, debitCents: x.credit_cents, creditCents: x.debit_cents }))
    }, actor, audit, true);
    db.exec('COMMIT');
    return made;
  } catch (error) {
    db.exec('ROLLBACK');
    throw error;
  }
}

function trialBalance(db, from, to) {
  if (from && !dateOk(from) || to && !dateOk(to) || from && to && from > to) throw new Error('Invalid report date range');
  const rows = db.prepare(`SELECT a.id,a.code,a.name,a.type,
    COALESCE(SUM(CASE WHEN (? IS NULL OR e.entry_date>=?) AND (? IS NULL OR e.entry_date<=?) THEN l.debit_cents ELSE 0 END),0) debit_cents,
    COALESCE(SUM(CASE WHEN (? IS NULL OR e.entry_date>=?) AND (? IS NULL OR e.entry_date<=?) THEN l.credit_cents ELSE 0 END),0) credit_cents
    FROM accounts a LEFT JOIN ledger_lines l ON l.account_id=a.id LEFT JOIN ledger_entries e ON e.id=l.entry_id
    GROUP BY a.id ORDER BY a.code`).all(from || null, from || null, to || null, to || null, from || null, from || null, to || null, to || null);
  return rows.map(row => ({ ...row, debit_cents: Number(row.debit_cents), credit_cents: Number(row.credit_cents), balance_cents: Number(row.debit_cents) - Number(row.credit_cents) }));
}

function profitAndLoss(db, from, to) {
  const rows = trialBalance(db, from, to).filter(x => x.type === 'income' || x.type === 'expense');
  const incomeCents = rows.filter(x => x.type === 'income').reduce((n, x) => n + x.credit_cents - x.debit_cents, 0);
  const expenseCents = rows.filter(x => x.type === 'expense').reduce((n, x) => n + x.debit_cents - x.credit_cents, 0);
  return { from: from || null, to: to || null, incomeCents, expenseCents, netProfitCents: incomeCents - expenseCents, accounts: rows };
}

module.exports = {
  ACCOUNT_TYPES, migrate, dateOk, validateLines, createEntry,
  createEntryInTransaction: (db, input, actor, audit) => createEntry(db, input, actor, audit, true),
  reverseEntry, trialBalance, profitAndLoss
};
