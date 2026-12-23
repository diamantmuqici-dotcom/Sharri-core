"""SHARRI CENTER -- a visual history (2000-2026).

No narration. Photographs, documents, dates, Albanian text, quiet music.
Every fact below is traceable to a source listed in the `sources` scene.
Nothing is invented: where the archive is empty, the film says so.
"""

FPS = 30
W, H = 1920, 1080

# ---------------------------------------------------------------- palette
INK = (9, 8, 7)
INK2 = (17, 15, 13)
PAPER = (238, 231, 219)
PAPER_DIM = (176, 167, 154)
GOLD = (198, 162, 100)
GOLD_L = (231, 205, 158)
RED = (237, 27, 36)
MUTED = (138, 129, 117)

ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII"}

# ---------------------------------------------------------------- scenes
# each scene: dict(start=..., dur=..., kind=..., ...)
S = []
_t = 0.0


def scene(dur, kind, **kw):
    global _t
    d = dict(start=round(_t, 3), dur=dur, kind=kind)
    d.update(kw)
    S.append(d)
    _t += dur
    return d


# 1 -- cold open
scene(19.0, "cold",
      eyebrow="DOKUMENTAR HISTORIK",
      title="SHARRI CENTER",
      place="Komoran \u00b7 Llapushnik",
      period="2000 \u2014 2026",
      note="Nga regjistrimi i par\u00eb, deri te qendra e sotme.")

# 2 -- chapter I
scene(9.5, "chapter", num=1, title="FILLIMI", period="15 qershor 2000")
scene(27.0, "dossier",
      kicker="DOKUMENTI M\u00cb I VJET\u00cbR I GJETUR",
      date="15 QERSHOR 2000",
      headline="Regjistrimi i par\u00eb",
      facts=[("Subjekti", "Afrim Av. Hyseni B.I."),
             ("Emri tregtar", "N.T.P. \u00abShari\u00bb"),
             ("Numri unik", "NUI 811300459"),
             ("Vendndodhja", "Komoran, Gllogoc \u2014 Drenas")],
      aside="N.T.P. \u2014 nd\u00ebrmarrje e tregtis\u00eb private. Emri i regjistruar: \u00abShari\u00bb.",
      source="Burimi: regjistri i bizneseve t\u00eb Kosov\u00ebs (ARBK)")
scene(18.0, "map", title="Komoran",
      sub="Komuna e Gllogocit \u2014 Drenas, Kosov\u00eb",
      note="Aty ku filloi gjith\u00e7ka.")

# 3 -- chapter II
scene(9.5, "chapter", num=2, title="NGA DYQANI TE QENDRA", period="2000 \u2014 2018")
scene(21.0, "textcard",
      date="2015",
      title="Emri tashm\u00eb \u00ebsht\u00eb \u00abSHARRI Center\u00bb",
      body="N\u00eb shkrimet e mediave t\u00eb vitit 2015, biznesi n\u00eb Komoran "
           "p\u00ebrmendet si \u00abSHARRI Center\u00bb, me pronar Afrim Hysenin.",
      source="Burimi: Kallxo.com, 2015")
scene(31.0, "poster", img="poster_2018", date="29 N\u00cbNTOR 2018",
      title="Loja e madhe shp\u00ebrbluese",
      body="Faqja zyrtare njofton fushat\u00ebn p\u00ebr 1\u201331 dhjetor 2018. "
           "N\u00eb poster, emri q\u00ebndron mbi dy adresa: Komoran dhe Llapushnik.",
      chips=["1 \u00d7 Peugeot 301", "10 \u00d7 Samsung", "10 \u00d7 Nokia",
             "1 \u00d7 iPhone 7+", "1 \u00d7 Hoverboard", "2 \u00d7 Tablet Vivax"],
      source="Burimi: postimi zyrtar n\u00eb Facebook, 29.11.2018")
scene(15.0, "identity", img="identity_2018",
      title="Identiteti i at\u00ebhersh\u00ebm",
      body="N\u00eb 2018 marka p\u00ebrdorte k\u00ebt\u00eb trolej\u00eb, me distinktivin \u00abSHC\u00bb.",
      source="Fragment nga postimi i vitit 2018")

# 4 -- chapter III
scene(9.5, "chapter", num=3, title="SHOQ\u00cbRIA", period="25 n\u00ebntor 2019")
scene(29.0, "dossier",
      kicker="TRANZICIONI ZYRTAR",
      date="25 N\u00cbNTOR 2019",
      headline="Nga biznes individual n\u00eb shoq\u00ebri",
      facts=[("Subjekti i ri", "SHARRI QT SH.P.K."),
             ("Numri unik", "NUI 811377177"),
             ("Kapitali", "600.000 \u20ac i deklaruar"),
             ("Pronar\u00ebt", "Afrim, Arif dhe Zenel Hyseni \u2014 33,33% secili")],
      aside="Biznesi individual mbyllet m\u00eb 25.11.2019 \u2014 i nj\u00ebjti dit\u00eb shoq\u00ebria e re regjistrohet.",
      source="Burimi: regjistri i bizneseve t\u00eb Kosov\u00ebs (ARBK)")
scene(21.0, "branches",
      title="Nj\u00ebsit\u00eb e regjistruara",
      items=["Nj\u00ebsia Nr. 1 \u2014 Restaurant Sharri (Komoran)",
             "Nj\u00ebsia Nr. 2 \u2014 Sharri Center (Llapushnik)",
             "Shari (Komoran)"],
      source="Burimi: regjistri i bizneseve t\u00eb Kosov\u00ebs (ARBK)")

# 5 -- chapter IV
scene(9.5, "chapter", num=4, title="DY ADRESA", period="Komoran \u00b7 Llapushnik")
scene(20.0, "photo", img="building_wide",
      title="Qendra sot",
      body="Fasada e kuqe dhe shkronjat e m\u00ebdha: adresa q\u00eb njihet nga t\u00eb gjith\u00eb.",
      source="Foto: pamje publike e nd\u00ebrtes\u00ebs, 2023")
scene(19.0, "photo", img="building_tall",
      title="Hyrja",
      body="N\u00ebn tend\u00ebn e kuqe, marketi dhe sh\u00ebrbimet e qendr\u00ebs.",
      source="Foto: pamje publike e nd\u00ebrtes\u00ebs, 2023")

# 6 -- chapter V
scene(9.5, "chapter", num=5, title="FUSHTA", period="2018 \u2014 2026")
scene(32.0, "poster", img="poster_2026", date="2025 / 2026",
      title="Loja shp\u00ebrbluese e radh\u00ebs",
      body="Bli nga markat pjes\u00ebmarr\u00ebse n\u00eb vler\u00eb 29,99 \u20ac ose m\u00eb shum\u00eb "
           "dhe fito shansin t\u00eb shp\u00ebrblehesh.",
      chips=["min. 29,99 \u20ac", "2 \u00d7 \u0160koda Kamiq 2026", "7 \u00d7 Samsung A57"],
      source="Burimi: postimi zyrtar i Sharri Center")
scene(22.0, "prizes", title="\u00c7mimet kryesore",
      items=["2 \u00d7 \u0160koda Kamiq 2026", "7 \u00d7 Samsung A57", "6 \u00d7 TV Samsung",
             "7 \u00d7 Frigorifer Delon", "3 \u00d7 Furr\u00eb Delon", "2 \u00d7 Lavatri\u00e7e Delon",
             "20 \u00d7 Voucher 50 \u20ac", "10 \u00d7 Voucher 100 \u20ac"],
      source="Burimi: postimi zyrtar i Sharri Center")

# 7 -- chapter VI
scene(9.5, "chapter", num=6, title="BRENDI DHE OFERTAT", period="2025 \u2014 2026")
for _img, _t1, _t2 in (("food", "Ushqim", "Oriz, kos, suxhuk, pa\u0161teta, turshi."),
                       ("drinks", "Pije", "Uj\u00eb, \u00e7aj i ftoht\u00eb, solle, pije energjike."),
                       ("nuts", "Arra", "Lajthi, f\u00ebst\u00ebk, badem, kikirik."),
                       ("sweets", "\u00cbmb\u00eblsira", "\u00c7okollat\u00eb, vafla, biskota."),
                       ("hygiene", "Higjien\u00eb", "Detergjente, shampo, peceta, pelena.")):
    scene(11.0, "gallery", img=_img, title=_t1, body=_t2,
          source="Burimi: materialet e ofertave, 2025")

# 8 -- chapter VII
scene(9.5, "chapter", num=7, title="SOT", period="2026")
scene(24.0, "today",
      title="Dy qendra, nj\u00eb standard",
      facts=[("Adresat", "Komoran \u00b7 Llapushnik"),
             ("Fushat", "Ushqim, higjien\u00eb dhe tekstil"),
             ("Kontakti", "+383 44 170 908"),
             ("Rrjetet", "@SharriCenter")],
      note="26 vjet nga regjistrimi i par\u00eb.",
      source="Burimet: faqja zyrtare e Sharri Center, 2024\u20132026")

# 9 -- sources
scene(18.0, "sources", title="BURIMET",
      items=["Regjistri i bizneseve t\u00eb Kosov\u00ebs (ARBK)",
             "Postimi zyrtar i Sharri Center \u2014 29.11.2018",
             "Kallxo.com \u2014 shkrim i vitit 2015",
             "Insajderi \u2014 2019",
             "Materialet e ofertave 2025\u20132026",
             "Fotografi publike t\u00eb nd\u00ebrtes\u00ebs, 2023"],
      note="Nuk u gjet asnj\u00eb fotografi e ambientit t\u00eb vitit 2000.")

# 10 -- final quote + logo
scene(30.0, "quote",
      text="\u00c7do histori e madhe fillon me nj\u00eb hap t\u00eb vog\u00ebl. "
           "E jona u nd\u00ebrtua me pun\u00eb, p\u00ebrkushtim dhe besimin e njer\u00ebzve. "
           "Nga dje n\u00eb sot, dhe drejt s\u00eb ardhmes \u2014 historia e SHARRI CENTER vazhdon.")
scene(20.0, "logo", title="SHARRI CENTER",
      tagline="Nj\u00eb histori q\u00eb vazhdon\nt\u00eb nd\u00ebrtohet bashk\u00eb me ju.",
      period="2000 \u2014 2026")

DUR = _t

if __name__ == "__main__":
    print(f"duration {DUR:.1f}s = {int(DUR//60)}:{int(DUR%60):02d}  scenes={len(S)}")
    for s in S:
        print(f"  {s['start']:7.2f}  {s['dur']:5.1f}  {s['kind']}")
