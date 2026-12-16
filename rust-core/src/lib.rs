//! Small, dependency-free domain kernel. This crate is not yet wired into the running Node/SQLite API.
//! All money is integer minor-units; callers must supply validated IDs and persist atomically.
use std::collections::BTreeMap;

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub struct Money(i64);
impl Money {
    pub fn from_minor_units(value: i64) -> Result<Self, DomainError> {
        if value < 0 { return Err(DomainError::NegativeMoney); }
        Ok(Self(value))
    }
    pub fn minor_units(self) -> i64 { self.0 }
    pub fn checked_mul(self, quantity: u32) -> Result<Self, DomainError> {
        self.0.checked_mul(i64::from(quantity)).map(Self).ok_or(DomainError::AmountOverflow)
    }
    pub fn checked_add(self, other: Self) -> Result<Self, DomainError> {
        self.0.checked_add(other.0).map(Self).ok_or(DomainError::AmountOverflow)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Product { pub id: u64, pub sku: String, pub price: Money, pub on_hand: u64 }
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SaleLine { pub product_id: u64, pub quantity: u32, pub unit_price: Money }
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct JournalLine { pub account: String, pub debit: Money, pub credit: Money }
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Sale { pub lines: Vec<SaleLine>, pub total: Money, pub journal: Vec<JournalLine> }

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum DomainError { EmptySale, UnknownProduct(u64), ZeroQuantity, InsufficientStock(u64), NegativeMoney, AmountOverflow, UnbalancedJournal }

/// Validates the entire sale before mutating inventory. Persistence must wrap the returned
/// inventory changes, sale record and journal in one database transaction.
pub fn prepare_cash_sale(products: &BTreeMap<u64, Product>, requested: &[(u64, u32)]) -> Result<Sale, DomainError> {
    if requested.is_empty() { return Err(DomainError::EmptySale); }
    let mut total=Money(0);
    let mut lines=Vec::with_capacity(requested.len());
    for &(id,quantity) in requested {
        if quantity==0 { return Err(DomainError::ZeroQuantity); }
        let product=products.get(&id).ok_or(DomainError::UnknownProduct(id))?;
        if u64::from(quantity)>product.on_hand { return Err(DomainError::InsufficientStock(id)); }
        let line_total=product.price.checked_mul(quantity)?;
        total=total.checked_add(line_total)?;
        lines.push(SaleLine{product_id:id,quantity,unit_price:product.price});
    }
    let journal=vec![
        JournalLine{account:"1000-CASH".into(),debit:total,credit:Money(0)},
        JournalLine{account:"4000-SALES".into(),debit:Money(0),credit:total},
    ];
    let debit=journal.iter().try_fold(Money(0),|sum,line|sum.checked_add(line.debit))?;
    let credit=journal.iter().try_fold(Money(0),|sum,line|sum.checked_add(line.credit))?;
    if debit!=credit { return Err(DomainError::UnbalancedJournal); }
    Ok(Sale{lines,total,journal})
}

#[cfg(test)]
mod tests {
    use super::*;
    fn catalog(stock:u64,price:i64)->BTreeMap<u64,Product>{BTreeMap::from([(7,Product{id:7,sku:"SKU-7".into(),price:Money(price),on_hand:stock})])}
    #[test] fn computes_minor_units_and_balanced_journal(){let sale=prepare_cash_sale(&catalog(4,1299),&[(7,2)]).unwrap();assert_eq!(sale.total.minor_units(),2598);assert_eq!(sale.journal[0].debit.minor_units(),sale.journal[1].credit.minor_units());}
    #[test] fn rejects_oversale_without_mutating_catalog(){let stock=catalog(1,100);assert_eq!(prepare_cash_sale(&stock,&[(7,2)]),Err(DomainError::InsufficientStock(7)));assert_eq!(stock[&7].on_hand,1);}
    #[test] fn rejects_overflow(){let price=Money(i64::MAX);let p=BTreeMap::from([(1,Product{id:1,sku:"X".into(),price,on_hand:2})]);assert_eq!(prepare_cash_sale(&p,&[(1,2)]),Err(DomainError::AmountOverflow));}
    #[test] fn refuses_zero_and_empty_lines(){assert_eq!(prepare_cash_sale(&catalog(1,100),&[]),Err(DomainError::EmptySale));assert_eq!(prepare_cash_sale(&catalog(1,100),&[(7,0)]),Err(DomainError::ZeroQuantity));}
}
