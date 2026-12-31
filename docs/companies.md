# Companies

The atlas names companies that official records list as makers in a country. Country level only: no towns, site names, addresses or contacts.

## Where names come from

| Source | Names | Class |
|---|---|---|
| EMA product information, Annex II | Makers of the biological active substance | Official: commercial drug substance |
| WHO prequalification, medicine and API pages | Sites making the finished product and its active ingredient | Official: drug product and drug substance |
| WHO prequalification, vaccine pages | The manufacturer. The country is its address or, failing that, its regulator's | Indirect: drug product |

A record shows that a company is **named** as a maker for a product. It does not show that a plant is running now, how much it makes, or who owns the company. WHO's finished-product sites can include firms that only pack or test. Those we recognised are left out, as are sites WHO marks as suspended, intermediate only or diluent only.

Names do not feed tiers or the Overview bands. The same records already do, so counting names would count them twice.

## Joining names

`pipelines/companies.py` joins names that differ only in spelling, punctuation or legal form. `data/curated/company_names.csv` lists names that start a certain way and belong to one company, so "Lonza Biologics Tuas" shows as "Lonza". The longest match wins. A blank company leaves the name out.

- Join only names that carry the same company name. Ownership needs its own dated source and is not recorded yet: Genentech stays Genentech.
- Never join on a shared first word alone. Merck KGaA and Merck Sharp & Dohme are unrelated.
- An empty list reads "No company named in our sources", never "none".

## Stated capacity

Not built yet. A figure may be shown only where the company has published it itself, quoted and dated. Never estimate, add up, rank or score capacity.

## Refresh

`who_makers.py` runs monthly. It opens pages for new products and the 60 pages read longest ago. `ema_sites.py` is run by hand each quarter.
