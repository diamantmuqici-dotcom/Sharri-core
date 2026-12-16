# Shënime për administratorin (Shqip)

## Nisja lokale
Kërkohet Node.js 22.5 ose më i ri. Në dosjen e projektit ekzekutoni `npm test`, pastaj `npm start` dhe hapni `http://localhost:3000`. Në konfigurimin e parazgjedhur serveri dëgjon në të gjitha ndërfaqet e rrjetit për mjedisin e demonstrimit; kufizojeni me firewall dhe mos e ekspozoni në internet.

## Regjistrimi fillestar
Regjistroni pronarin vetëm në kompjuter të autorizuar, me fjalëkalim të gjatë unik. Ky është prototip lokal një-përdoruesësh: nuk ofron MFA, role reale, rrjedhë rikuperimi apo menaxhim administratorësh. Ruani dosjen `data/` në mënyrë të sigurt; databaza nuk është e enkriptuar.

## Kufijtë e përdorimit
POS-i demonstron ruajtje lokale, zbritje stoku dhe hyrje debit/kredit. Nuk lëshon kupon fiskal dhe nuk zëvendëson sistemin e aprovuar ATK. Mos e përdorni për kontabilitet zyrtar, listëpagesa, të dhëna personale reale apo migrim Rikont. Para përdorimit real kërkohen certifikimi përkatës, kontroll profesional dhe dokumentacion vendor.
