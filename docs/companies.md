# Companies

The atlas names companies that official records list as makers in a country. Country level only: no towns, site names, addresses or contacts.

## Where names come from

| Source | Names | Class |
|---|---|---|
| EMA product information, Annex II | Makers of the biological active substance | Official: commercial drug substance |
| WHO prequalification, medicine and API pages | Sites making the finished product and its active ingredient | Official: drug product and drug substance |
| US medicine labels on DailyMed, placed by FDA registration | Establishments the label lists for manufacture or API manufacture | Indirect: the modality is read from the medicine's name, and NLM does not check labels |
| GMP certificates from Anvisa, Brazil's regulator | Plants, in Brazil and abroad, with a certificate still in date | Official: chemical active ingredients and finished medicines |
| Medicine registers of Singapore and Ukraine | Firms the register says do a production step; otherwise, the only firm listed for a medicine. From Ukraine, only makers in Ukraine | Official where the step is stated, indirect where it is not |
| Medicine registers of Azerbaijan and Moldova | The only firm listed for a medicine, in any country | Indirect: the register does not say what the firm does, which may be only releasing batches |
| Colombia's list of medicine codes | The only maker listed for a product licensed to be made in Colombia | Official: finished medicines |
| Licence lists from the regulators of Ghana and Rwanda | Companies licensed to make medicines there | Official: finished medicines |
| Single records found by hand: papers, regulators' pages, companies' own reports | Makers the record names, with the product | As the record: official, indirect or announcement |
| WHO prequalification, vaccine pages | The manufacturer. The country is its address or, failing that, its regulator's | Indirect: drug product |

A record shows that a company is **named** as a maker for a product. It does not show that a plant is running now, how much it makes, or who owns the company. WHO's finished-product sites can include firms that only pack or test. Those we recognised are left out, as are sites WHO marks as suspended, intermediate only or diluent only.

Names do not feed tiers or the Overview bands. The same records already do, as one record per country, modality and stage, so counting names would count them twice. Ghana's and Rwanda's licence lists do so through their rows in `evidence.csv`.

## US labels

A label gives each establishment's name, DUNS number and task, but no country. FDA's registrations file (DECRS) gives the country for the same number. `us_labels.py` joins the two on the number alone. An establishment that is not in the file is left out, never guessed. In December 2026, 2,326 of 2,349 were found, and the names in the two files shared a word for 2,303 of them. The other 23 are mostly renamed or sold.

- Only labels revised in the last 24 months, and only medicines with an NDA, ANDA or BLA. Compounders, homeopathy and medical gases are left out.
- "API manufacture" is read as drug substance and "manufacture" as drug product. Many labels do not name the API maker, so an absence means nothing.
- Labels from known repackers (`REPACKERS`) are not opened.
- DECRS adds only the country. It never confirms a modality.
- DUNS numbers, addresses and contacts are never published. The label cache and the FDA file stay outside the repository.

## Brazil's GMP certificates

Anvisa certifies plants in Brazil and plants abroad that supply Brazil. `anvisa_gmp.py` keeps certificates that are valid and in date.

- The active-ingredient file is updated daily. The finished-medicine file had no certificate newer than June 2025 when read in December 2026, so newer finished-medicine plants are missing, and a certificate cancelled since then would still show. Its last certificates run out in June 2027.
- "Granel" (bulk) must be among the certified steps. Plants certified only for packing are left out, as are medical gases.
- Sterile lines are shown as sterile fill-finish. Biological active ingredients and non-sterile biologicals are left out, because the certificate does not say which modality they are.
- Five firms listed under China have a Taiwan address on the certificate, and are placed in Taiwan (`IN_TAIWAN`).
- Each certificate is shown by its process number and last valid day. The link opens the folder of files, because Anvisa gives no page per certificate that we could link to.
- Addresses and tax numbers are never stored.

## National medicine registers

`singapore_makers.py`, `azerbaijan.py`, `moldova.py`, `ukraine.py` and `colombia_makers.py` keep the names of the makers they count, under `makers` in each snapshot. The rules for which entries count are the same as for the country's records, so a name never appears where the register adds nothing to the country.

- `register_names.py` cuts off legal forms in the register's language, plants and a repeated country. Entries that describe a plant in Azerbaijani or Romanian instead of naming a firm are left out.
- Azerbaijan spells foreign names by sound ("Farmstandart"). `company_names.csv` joins the spellings we recognised. The rest show as printed.
- Ukrainian names are shown in the country's official Latin spelling unless `company_names.csv` gives the firm's own.
- Registers keep entries for years, so a firm may since have been renamed, sold or closed.
- Packers and distilleries we recognised are left out with a blank company.

## Single records found by hand

`data/curated/makers.csv`, with a file per batch or country in `data/curated/makers/`, holds makers named in one record: a paper that says who made the trial product, a regulator's page, a company's annual report.

- One line per company, modality and stage. `covers` is what the record names the company for, and the site links it to the record.
- `evidence_class` and `record_date` follow the rules for `evidence.csv`. A line drops off the site when the same record would lapse as evidence.
- Add only names the record itself prints, with the country stated in it or plain from the company's address in it. Say nothing about what the record leaves out.
- An undated record can name makers as indirect evidence only. Leave its date blank and say in `covers` that it is undated.
- These lines never feed a grade. If the record also fills an empty entry, that needs its own row in `evidence.csv`.
- A source whose terms restrict reuse needs the owner's approval for the record, as for evidence.

## Official lists copied by hand, January 2027

The owner approved these four sources, and only these, on 2 January 2027. They are read again each quarter.

- **Pakistan**, minutes of the Central Licensing Board from April 2024 to August 2026: companies whose licence or dosage-form section the Board approved, renewed or regularised. Left out: veterinary firms, stores and laboratories alone, and anything deferred, refused, suspended, and psychotropic sections waiting for a narcotics clearance. Only six meetings in this period are published where we could find them, so many makers are missing.
- **Algeria**, ministry list of 9 July 2026: establishments approved to make medicines. The list gives no dosage forms. We show them under small-molecule drug product, as indirect evidence, because that is the likeliest reading and not because the list says so. Left out: medical gases, dental firms, one radiopharmaceutical firm, and names that do not show whether the firm makes medicines.
- **Panama**, ministry list of May 2026: makers of human medicines whose GMP certificate was still in date on 2 January 2027.
- **Lebanon**, an undated ministry page with the companies' own descriptions: indirect evidence. Supplement makers and one firm that describes no medicine are left out.

The owner approved three more lists the same day. None gives dosage forms, so they are shown like Algeria's.

- **Nepal**, the regulator's undated page of domestic industries: firms marked as making human medicines by modern medicine. It gives no licence status. Left out: veterinary firms, chemical, hygiene and packaging works, and names that do not suggest medicines.
- **Hong Kong**, licensed manufacturers, updated 8 May 2026. Left out: medical gases and two cell therapy or regenerative medicine firms.
- **Philippines**, licence pages that show no update date. Only part of the list could be read. Firms are named when the licence shown was still in date on 2 January 2027 and the name clearly suggests medicines, because the same licence covers gases, cosmetics and herbal products. `covers` gives the licence's last day, so take a line out when it has passed.
- Where an unrelated firm elsewhere has the same name, the country is added ("Apex Pharmaceuticals Nepal"), so their pages do not merge.

The owner approved six more lists later the same day. Chile's would not download, so the owner supplied it by hand later.

- **Nigeria**, the regulator's inspection list for finished medicines: local makers with a satisfactory outcome, and makers whose inspection follow-up was still open. Official evidence, with the forms the list states. The list is undated. Its latest inspections are from late August 2024, so 31 August 2024 stands as the date. Left out: unsatisfactory, suspended, closed and idle makers, antiseptic and external-liquid firms, one firm that also makes veterinary products, and rows with no stated form.
- **El Salvador**, certified laboratories: certificates still in date on 2 January 2027. The file was posted in February 2025 and that date is used. Most other certificates on it have run out and may have been renewed. Two end on 31 January 2027: check them at the next review.
- **Belarus**, register of GMP certificates: indirect evidence, type not stated, as for Algeria. Left out: gas and industrial firms, antiseptics, veterinary and herbal firms, and names we could not match to medicines.
- **Tanzania**, an undated page of domestic makers: indirect evidence with the forms it states. Left out: veterinary firms and plants under construction.
- **Ecuador**, GMP certificates, cut-off 15 December 2026: medicine makers whose certificate was still in date on 2 January 2027. Official evidence. Forms come from the production part of each certificate. Left out: gases, firms certified only for packaging, one soap and cosmetics firm, and one sole trader. Never copy tax numbers or addresses.

The owner approved five European lists the same day. Four are used.

- **Romania**, an undated list with the scope of each maker: indirect evidence, because it carries no date. Left out: gases, testing laboratories, active ingredients, homeopathic firms, and firms listed only for packaging or batch release.
- **Czechia**, authorisation holders on 3 February 2025 with EU scope codes: official evidence. Named when a code for making sterile (1.1.1, 1.1.2) or non-sterile (1.2.1) medicines is listed. Left out: gases, herbal and homeopathic firms, external liquids alone, "other" forms alone, packaging, testing and batch release. Codes for cell and gene therapy trial medicines are left out because the list does not say whose cells are used.
- **Bosnia and Herzegovina**, makers' register of 13 March 2026: indirect evidence, type not stated. Left out: gas firms, and one firm we could not match to medicines.
- **Slovenia**, licence holders on 30 November 2026: indirect evidence, type not stated. The list mixes makers with wholesalers, laboratories and gas firms, so only firms whose name says they make medicines, or that the atlas already names as makers there, are included.
- **Malta** is not used. Its list of 2 July 2026 puts firms that make medicines and firms that only pack or release them under one heading, and release does not count as making.

The owner then supplied three more files by hand.

- **Portugal**, authorised entities, file dated 9 January 2026: indirect evidence, type not stated. Named when authorised to manufacture (F) human medicines (H), plus one antibiotic ingredient maker. Left out: gases, cannabis, logistics firms, quality control, import and batch certification alone, one suspended firm, a training institute, and biological, cell, radiopharmaceutical or trial-only firms whose product the list does not state.
- **Chile**, pharmaceutical production laboratories, August 2026: indirect evidence, type not stated. The two radioactive-medicine makers are placed by name. Left out: a gas firm, two firms known for herbal or natural products, and one licence in a person's name. Never copy tax numbers, addresses or staff names from this file.
- **South Africa**, active licences signed off by 1 December 2026. The owner supplied two tables: active-ingredient makers, and all 72 entries of manufacturers and packers. Most licences do not say what is made, so those are indirect evidence, type not stated; where the licence names the products it is official. Left out: licences for packing, testing or import alone; cannabis, complementary, herbal and veterinary firms; the antivenom maker, whose product the licence does not state; firms we could not match to medicines; one enzyme maker; and two licences issued in December 2021, because licences on the page run five years and those dates have just passed (their printed expiry was cut off). Never copy addresses, phone numbers, emails or pharmacists' names from this page.

## Malaysia's open register, January 2027

`data/curated/makers/2027-01-malaysia.csv` joins two open files from Malaysia's regulator (CC BY 4.0) on the company code both carry: registered products and licensed manufacturers. A firm is named when it holds a current manufacturing licence and the register names it as maker of a prescription medicine, a biological or a PET tracer. Traditional, veterinary and over-the-counter products do not count, nor do medical gases, and one distributor is left out. The register does not say which step the maker does. Read again each quarter.

## National licence lists

`data/curated/licensed_makers.csv` is copied by hand from the lists Ghana and Rwanda publish as PDFs. Neither states reuse terms. The owner agreed on 31 December 2026 to show company names with credit and a link, and they stay out of the download.

- Each entry prints the licence's last valid day. A licence may have run out since the list came out, and may have been renewed.
- A list is dropped 12 months after its date. Look for a newer one each quarter.
- Ghana's September 2026 PDF does not read cleanly. Rows whose name could not be matched to its products were left out, including Letap, Atlantic Lifesciences, Entrance, Pokupharma and Dannex Ayrton Starwin.
- Rwanda's list also covers devices, sanitisers, tobacco and an unfinished intermediate. Only the finished medicine is used.

## Joining names

`pipelines/companies.py` joins names that differ only in spelling, punctuation or legal form. `data/curated/company_names.csv` lists names that start a certain way and belong to one company, so "Lonza Biologics Tuas" shows as "Lonza". The longest match wins. A blank company leaves the name out.

- Join only names that carry the same company name. Ownership needs its own dated source and is not recorded yet: Genentech stays Genentech.
- Never join on a shared first word alone. Merck KGaA and Merck Sharp & Dohme are unrelated.
- An empty list reads "No company named in our sources", never "none".

## Stated capacity

`data/curated/capacity.csv` holds figures a company has published about its own plants, word for word, with a link and the date they describe. Never estimate, convert, add up, rank or score them.

- Capacity that exists, not capacity that is planned, expected or "potential".
- Leave town and site names out of the quote.
- `item` and `axis` are our reading of what the plant makes.
- A figure is dropped from the site 24 months after its record date.
- The first batch comes from annual reports filed with the US SEC. Long filings are cut short by our reading tool, so a company with no row may still state a figure.

## Refresh

`who_makers.py`, `anvisa_gmp.py` and the five registers run monthly. `who_makers.py` opens pages for new products and the 60 pages read longest ago. `ema_sites.py` and `us_labels.py` are run by hand each quarter.

## Company pages

The build also writes `web/public/data/company/`, the same records arranged by company and split by first letter. Searching for a company colours the countries where records name it, and its page lists what each record names it for. Countries are in order of name, never ranked.

## Medicine pages

`pipelines/medicines.py` arranges the same records by medicine: for each one, the countries where a record names a maker of the active substance or of the finished medicine. It writes `web/public/data/medicine/`, split by first letter, and `index/medicines.json` for the search box. Searching for a medicine, or an EU brand of it, colours those countries.

- Sources: EMA documents, WHO prequalification and US labels. Brazil's certificates and the licence lists name no medicine, so they are left out.
- EMA documents print the brand. `ema.py` keeps each brand's common name, and whether it is a biosimilar, in `ema.json` every month.
- A name is cut down to its ingredients: salts, strengths, forms and the four-letter US suffix for biologics go. Simple salts such as magnesium sulfate keep their whole name. Names join only when what is left is the same. Esters that act for longer, such as haloperidol decanoate, stay apart.
- `data/curated/medicine_names.csv` joins different names for one medicine ("acetaminophen" and paracetamol). Kind `name` is shown and searchable. Kind `spelling` only joins a misprint or a form. Labels do contain misprints.
- Vaccines, blood products and fluids are grouped by `GROUPS`, because their printed names are long descriptions. All influenza vaccines share a page.
- One country on record is mostly a sign of few records. Never write "only made in".
- None of this feeds a tier or a band.
- Annex II names every maker authorised for an EU product's biological active substance. So for those products the atlas can say how many rest on one country (`authorised` in `medicines.py`, `concentrated` in `modalities.py`). That holds for the EU product only, never for the medicine worldwide.
- `shortages.py` adds the shortages regulators list now. Only entries FDA marks "Current" are used: its "To Be Discontinued" entries are single companies leaving, not shortages. Each list covers its own market, and shortages of medicines without a page are left out.
