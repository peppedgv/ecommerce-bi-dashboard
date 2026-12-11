# Le consegne in ritardo costano stelle — Dashboard BI e-commerce

Progetto di business intelligence su circa 100.000 ordini e-commerce reali:
come i ritardi di consegna impattano recensioni e ricavi, e dove si
concentra il danno. Progetto portfolio di Giuseppe Di Giovanni (Junior
Data & AI Analyst, 8+ anni in operazioni e-commerce farmaceutico).

**Apri `dashboard.html` nel browser**: è una dashboard interattiva
autoconsistente (KPI, filtri funzionanti per periodo / categoria / stato /
stato di consegna, grafici collegati e tabelle di dettaglio). Nessun
server necessario.

## Domanda di business

I ritardi di consegna sono un problema operativo; sono anche un problema
commerciale misurabile? Quanto voto si perde quando un ordine arriva in
ritardo, a quale soglia di ritardo il danno esplode, e quali categorie,
stati e venditori portano l'esposizione?

## Risultati chiave (verificati dal livello SQL)

- Ordini puntuali: voto medio **4,29/5**; ordini in ritardo: **2,27/5** —
  un calo di **2,02 punti**. Gli ordini in ritardo sono il 6,77% ma
  valgono R$ 985.924 di ricavo (7,46%).
- Il danno si concentra **dopo il quarto giorno**: 1–3 giorni → 3,29/5
  (25,1% di voti 1 stella); 4–7 giorni → 2,11/5 (58,6% 1 stella); 15+
  giorni → 1,72/5 (69,1% 1 stella, contro 6,6% degli ordini puntuali).
- La geografia conta: RJ ha il 12,11% di ritardi e un calo di 2,33 punti
  quando è in ritardo; SP il 4,49% (calo 1,78 punti).
- Categorie top per ricavo: salute e bellezza (R$ 1,23M), orologi e
  regali (R$ 1,17M), letto/bagno/tavola (R$ 1,02M) — tutte con ritardi
  intorno al 7,5%: il problema è sistemico, non di categoria.

**Raccomandazione:** trattare la soglia dei 4 giorni come un allarme
operativo: contatto proattivo del cliente e gestione accelerata per gli
ordini a rischio di superarla, partendo dagli stati con il calo più alto
(RJ per primo) e dai venditori top con i peggiori tassi di ritardo.

## Dati

Brazilian E-Commerce Public Dataset by Olist: ordini reali e anonimizzati
(99.441 ordini; 96.470 consegnati analizzati), settembre 2016 – agosto
2018. Scaricato l'11/12/2026 dalla copia GitHub ufficiale di Olist
(`olist/work-at-olist-data`); pubblicato anche su Kaggle (CC BY-NC-SA
4.0). I CSV grezzi non sono nel repo (dimensione); `build.py` documenta la
fonte e li attende in `data_raw/`. Gli output aggregati sono in `data/`,
con un campione di 500 righe dell'export per la dashboard.

## Metodo (prima SQL, poi dashboard)

`queries.sql` è il cuore analitico — ogni numero della dashboard nasce da
una sua query: tabella dei fatti a livello ordine con CTE e finestre
`ROW_NUMBER` (deduplicazione recensioni, articolo principale), KPI, trend
mensile con medie mobili e crescita mese su mese, evidenza ritardo-voto,
performance per categoria con `RANK`, indice di calo per stato, top
venditori, segmentazione RFM con `NTILE`, export per i filtri della
dashboard. `build.py` carica i CSV in SQLite, esegue le query ed esporta
i risultati, **verificando** che i KPI ricalcolati dal payload della
dashboard coincidano esattamente con la query SQL. `make_dashboard.py`
genera `dashboard.html` autoconsistente (JS vanilla + SVG inline, nessuna
dipendenza esterna).

Definizioni: solo ordini consegnati; ricavo = prezzi degli articoli (GMV,
trasporto escluso); ritardo = consegna dopo la data stimata; categoria
dell'ordine = categoria dell'articolo più caro.

## Come eseguire

```bash
# 1. scarica gli 8 CSV Olist in data_raw/ (vedi testata di build.py)
python3 build.py           # SQL -> data/*.csv + dashboard_data.json (+ verifica)
python3 make_dashboard.py  # -> dashboard.html
```

## Limiti

- Dati osservazionali: la relazione ritardo-voto è forte e monotona ma
  non è un esperimento randomizzato.
- Voti presenti per 95.824 ordini su 96.470 (99,3%); chi recensisce è
  autoselezionato.
- I mesi del 2016 sono radi (avvio dataset); la dashboard parte di
  default da gennaio 2017.
- Il ricavo è GMV ai prezzi degli articoli; commissioni, resi ed economia
  del trasporto sono fuori ambito.
