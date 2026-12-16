'use strict';
function migrate(db) {
  db.exec(`CREATE TABLE IF NOT EXISTS stock_movements (
    id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id),
    quantity_delta INTEGER NOT NULL CHECK(quantity_delta != 0), reason TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual', source_id TEXT, actor TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  ); CREATE INDEX IF NOT EXISTS idx_stock_product_date ON stock_movements(product_id,created_at,id);`);
}
function adjust(db, {productId, quantityDelta, reason}, actor, audit=()=>{}) {
  if (!Number.isSafeInteger(productId) || productId < 1 || !Number.isSafeInteger(quantityDelta) || quantityDelta === 0 || Math.abs(quantityDelta) > 100000000 || typeof reason !== 'string' || !reason.trim() || reason.trim().length > 500) throw new Error('Product, non-zero quantity and traceable reason are required');
  db.exec('BEGIN IMMEDIATE');
  try {
    const product=db.prepare('SELECT id,stock FROM products WHERE id=?').get(productId);
    if(!product)throw new Error('Product not found');
    if(product.stock+quantityDelta<0)throw new Error('Adjustment would make stock negative');
    db.prepare('UPDATE products SET stock=stock+? WHERE id=?').run(quantityDelta,productId);
    const id=db.prepare('INSERT INTO stock_movements(product_id,quantity_delta,reason,source,actor) VALUES(?,?,?,\'manual\',?)').run(productId,quantityDelta,reason.trim(),actor).lastInsertRowid;
    audit(actor,'stock_adjusted',`product=${productId}; delta=${quantityDelta}; reason=${reason.trim()}`);
    db.exec('COMMIT');return {id:Number(id),productId,quantityDelta,stockAfter:product.stock+quantityDelta};
  }catch(error){db.exec('ROLLBACK');throw error;}
}
function record(db, productId, quantityDelta, reason, actor, source, sourceId) {
  if(!Number.isSafeInteger(quantityDelta)||quantityDelta===0)throw new Error('Invalid stock movement');
  db.prepare('INSERT INTO stock_movements(product_id,quantity_delta,reason,source,source_id,actor) VALUES(?,?,?,?,?,?)').run(productId,quantityDelta,reason,source,sourceId==null?null:String(sourceId),actor);
}
function history(db, productId, limit=100, offset=0) {
  if(!Number.isSafeInteger(productId)||productId<1)throw new Error('Invalid product id');
  return db.prepare('SELECT id,product_id,quantity_delta,reason,source,source_id,actor,created_at FROM stock_movements WHERE product_id=? ORDER BY id DESC LIMIT ? OFFSET ?').all(productId,Math.min(Math.max(limit,1),500),Math.max(offset,0));
}
module.exports={migrate,adjust,record,history};
