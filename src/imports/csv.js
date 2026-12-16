const MAX_BYTES = 10 * 1024 * 1024;
const MAX_ROWS = 10000;

function parseCsv(text) {
  if (typeof text !== 'string') throw new Error('CSV content must be text');
  if (Buffer.byteLength(text, 'utf8') > MAX_BYTES) throw new Error('CSV exceeds 10 MB limit');
  const source = text.replace(/^\uFEFF/, '');
  const rows = [];
  let row = [], field = '', quoted = false, afterQuote = false;
  for (let i = 0; i < source.length; i++) {
    const ch = source[i];
    if (quoted) {
      if (ch === '"' && source[i + 1] === '"') { field += '"'; i++; }
      else if (ch === '"') { quoted = false; afterQuote = true; }
      else field += ch;
      continue;
    }
    if (afterQuote && ch !== ',' && ch !== '\r' && ch !== '\n' && ch !== ' ' && ch !== '\t') throw new Error(`Unexpected character after quote at character ${i + 1}`);
    if (ch === '"') {
      if (field.length) throw new Error(`Unexpected quote at character ${i + 1}`);
      quoted = true; afterQuote = false;
    } else if (ch === ',') { row.push(field.trim()); field = ''; afterQuote = false; }
    else if (ch === '\r' || ch === '\n') {
      if (ch === '\r' && source[i + 1] === '\n') i++;
      row.push(field.trim()); field = ''; afterQuote = false;
      if (row.some(value => value !== '')) { rows.push(row); if (rows.length > MAX_ROWS + 1) throw new Error(`CSV exceeds ${MAX_ROWS} data row limit`); }
      row = [];
    } else { field += ch; if (ch !== ' ' && ch !== '\t') afterQuote = false; }
  }
  if (quoted) throw new Error('CSV has an unterminated quoted field');
  row.push(field.trim());
  if (row.some(value => value !== '')) rows.push(row);
  if (!rows.length) throw new Error('CSV is empty');
  const headers = rows.shift().map((h, i) => (i === 0 ? h.replace(/^\uFEFF/, '') : h).trim().toLowerCase());
  if (!headers.length || headers.some(h => !h)) throw new Error('CSV headers must be non-empty');
  if (new Set(headers).size !== headers.length) throw new Error('CSV has duplicate column headers');
  const records = rows.map((values, index) => {
    if (values.length > headers.length) throw new Error(`CSV row ${index + 2} has more fields than the header`);
    return { rowNumber: index + 2, values: Object.fromEntries(headers.map((header, i) => [header, values[i] ?? ''])) };
  });
  return { headers, records };
}

const aliases = {
  sku: ['sku', 'item_code', 'product_code', 'kodi', 'kodi artikullit', 'shifra'],
  name: ['name', 'product', 'description', 'emri', 'artikulli', 'pershkrimi', 'përshkrimi', 'emri i klientit', 'emri i furnitorit'],
  barcode: ['barcode', 'bar_code', 'ean', 'barkodi'],
  price: ['price', 'price_eur', 'selling_price', 'cmimi', 'cmimi shitjes', 'çmimi'],
  stock: ['stock', 'quantity', 'qty', 'sasia', 'stoku'],
  tax_number: ['tax_number', 'tax_id', 'fiscal_number', 'numri fiskal', 'numri fiskal i biznesit'],
  email: ['email', 'e-mail'],
  phone: ['phone', 'telephone', 'tel', 'telefoni'],
};
function field(record, key) {
  const header = aliases[key].find(name => Object.hasOwn(record.values, name));
  return header ? String(record.values[header] ?? '').trim() : '';
}
function priceToCents(value) {
  const clean = value.replace(/[€\s]/g, '');
  if (!/^[0-9.,]+$/.test(clean)) throw new Error('çmimi duhet të jetë numër jo-negativ');
  let normalized;
  if (clean.includes(',') && clean.includes('.')) {
    const decimal = clean.lastIndexOf(',') > clean.lastIndexOf('.') ? ',' : '.';
    const integer = clean.slice(0, clean.lastIndexOf(decimal)).replace(/[.,]/g, '');
    const fraction = clean.slice(clean.lastIndexOf(decimal) + 1);
    if (!/^\d+$/.test(integer) || !/^\d{1,2}$/.test(fraction)) throw new Error('format i paqartë i çmimit');
    normalized = `${integer}.${fraction}`;
  } else if (clean.includes(',')) {
    const parts = clean.split(',');
    if (parts.length === 2 && /^\d{1,2}$/.test(parts[1])) normalized = `${parts[0]}.${parts[1]}`;
    else if (parts.length > 2 && parts.slice(1).every(p => p.length === 3)) normalized = parts.join('');
    else throw new Error('format i paqartë i çmimit');
  } else {
    const parts = clean.split('.');
    if (parts.length > 2) throw new Error('format i paqartë i çmimit');
    if (parts.length === 2 && !/^\d{1,2}$/.test(parts[1])) throw new Error('çmimi mund të ketë maksimum dy decimale');
    normalized = clean;
  }
  const [whole, fraction = ''] = normalized.split('.');
  const cents = Number(whole) * 100 + Number((fraction + '00').slice(0, 2));
  if (!Number.isSafeInteger(cents)) throw new Error('çmimi është jashtë kufirit të sigurt');
  return cents;
}

function prepareRows(category, records, db) {
  if (!['products', 'customers', 'suppliers'].includes(category)) throw new Error('Unsupported import category');
  const prepared = [], errors = [], duplicates = [], seen = new Set(), seenBarcodes = new Set();
  for (const record of records) {
    try {
      let item, unique;
      if (category === 'products') {
        const sku = field(record, 'sku'), name = field(record, 'name');
        if (!sku || !name) throw new Error('kërkohen kodi/SKU dhe emri');
        const barcode = field(record, 'barcode') || null;
        const priceCents = priceToCents(field(record, 'price'));
        const stockRaw = field(record, 'stock') || '0';
        if (!/^\d+$/.test(stockRaw) || !Number.isSafeInteger(Number(stockRaw))) throw new Error('stoku duhet të jetë numër i plotë jo-negativ');
        unique = sku.toLowerCase();
        item = { sku, name, barcode, priceCents, stock: Number(stockRaw) };
        const exists = db.prepare('SELECT id FROM products WHERE lower(sku)=lower(?) OR (? IS NOT NULL AND barcode=?)').get(sku, barcode, barcode);
        if (exists) { duplicates.push({ rowNumber: record.rowNumber, key: sku, reason: 'SKU ose barkodi ekziston në katalog' }); continue; }
      } else {
        const name = field(record, 'name');
        if (!name) throw new Error('emri është i detyrueshëm');
        const taxNumber = field(record, 'tax_number') || null;
        const email = field(record, 'email') || null;
        const phone = field(record, 'phone') || null;
        unique = (taxNumber || `${name}\0${email || ''}`).toLowerCase();
        item = { name, taxNumber, email, phone };
        const table = category;
        const exists = taxNumber
          ? db.prepare(`SELECT id FROM ${table} WHERE lower(tax_number)=lower(?)`).get(taxNumber)
          : db.prepare(`SELECT id FROM ${table} WHERE lower(name)=lower(?) AND coalesce(lower(email),'')=lower(?)`).get(name, email || '');
        if (exists) { duplicates.push({ rowNumber: record.rowNumber, key: taxNumber || name, reason: 'regjistrimi ekziston' }); continue; }
      }
      if (seen.has(unique) || (category === 'products' && item.barcode && seenBarcodes.has(item.barcode))) { duplicates.push({ rowNumber: record.rowNumber, key: unique, reason: 'përsëritje brenda skedarit' }); continue; }
      seen.add(unique); if (category === 'products' && item.barcode) seenBarcodes.add(item.barcode); prepared.push({ rowNumber: record.rowNumber, item });
    } catch (error) { errors.push({ rowNumber: record.rowNumber, reason: error.message }); }
  }
  return { prepared, errors, duplicates };
}

module.exports = { MAX_BYTES, MAX_ROWS, parseCsv, prepareRows, priceToCents };
