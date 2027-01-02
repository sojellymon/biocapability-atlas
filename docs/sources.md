# Sources

`data/curated/sources.csv`, with any batch files in `data/curated/sources/`, is the register. A source id may appear only once. Status is one of:

- `live`: in use.
- `next`: useful, but its terms or format still need checking.
- `blocked`: must not be used.

"Live" sources were chosen for low licence risk, but `terms_checked` is blank until you have read the terms and dated it.

## The download

`pipelines/download.py` puts every live source's records in the download, except those in `HELD_BACK`. Before setting a source live, check that its terms allow passing the data on. If they do not, or are unclear, add it to `HELD_BACK`. WHO's datasets are held back because clause 5 of [WHO's dataset terms](https://www.who.int/about/policies/publishing/data-policy/terms-and-conditions) appears to bar transferring the data to a third party. Its lists of regulators carry no licence, and its [website notice](https://www.who.int/about/policies/copyright-notice) says extracts "may be reviewed, reproduced or translated for research or private study", with written permission needed for substantial portions, so they are held back too. Some regulator, news and research sites are held back because their terms are missing, unclear or bar republishing. `UNCLEAR` in that file lists them. Take one off when its terms are confirmed. A source whose `terms_note` says "no reuse terms found" is held back automatically.

## What each source can prove

| Source | Proves | Does not prove |
|---|---|---|
| WHO-Listed Authorities; ML3 and ML4 lists | Regulator standing, by product scope | Any manufacturing or treatment capability |
| WHO transitional list | That WHO recognised a regulator under an earlier scheme | That it is a WHO-Listed Authority, or has passed the newer evaluation |
| MHRA-GMDP, EudraGMDP | Licensed manufacturing activity | Capacity, utilisation, often the exact modality |
| MHRA register of licensed manufacturing sites (specials) | UK organisations licensed to make unlicensed medicines for individual patients, by product type | Trial or marketed supply, output, or whether a hospital makes the product or only prepares doses |
| FDA approval letters and review summaries for biological products | That FDA approved a product made in the named country; review summaries often say which steps | Steps the document leaves out or redacts, scale, or current output |
| Egyptian Drug Authority reports | Licensed or inspected manufacturing activity in Egypt | Capacity; often the exact modality, or whether supply is clinical or commercial |
| FDA DECRS | How many sites in a country are registered with FDA to make drugs or APIs for the US | Modality, scale, FDA approval, or sites that do not supply the US |
| US medicine labels (DailyMed), placed by FDA registration | Companies a current US label lists as makers, by country, and so that the country makes that type of medicine | Scale, current output, or medicines not sold in the US. Labels rarely name the API maker |
| GMP certificates from Anvisa, Brazil's regulator | Companies whose plants, in Brazil or abroad, hold a certificate still in date | Scale, current output, plants that do not supply Brazil, or the modality of a biological active ingredient |
| ClinicalTrials.gov, ICTRP | Clinical research activity | Local manufacturing |
| EU Clinical Trials Information System (CTIS) | Open medicine trials authorised in an EU or EEA country that ClinicalTrials.gov misses, as a count | Trials outside Europe, manufacturing, or an exact count: matching by title can miss a duplicate or drop a separate trial |
| Europe PMC, trial numbers in abstracts | That a paper from the last 24 months reports a medicine trial registered somewhere other than ClinicalTrials.gov, and the country it is placed in | How many trials a country runs: unpublished and running trials, and abstracts without the number, are missing. Found by rule, and 6 of 100 checked were wrong |
| UMIN Clinical Trials Registry (Japan) | Medicine trials in Japan by planned start year, when no matching number or title turns up on ClinicalTrials.gov | Trials open now (many records are never updated), trials on jRCT, a trend in research, or an exact count: matching by title can miss a duplicate or drop a separate trial |
| Australian New Zealand Clinical Trials Registry | Medicine trials with a site in Australia or New Zealand, by start year, when no matching number or title turns up on ClinicalTrials.gov | Trials open now, a trend in research, the register's trials in other countries |
| MFDS trial approvals (South Korea) | Medicine trials the regulator approved each year, by phase and by where the medicine was developed | That a trial started or is open, trials missing from ClinicalTrials.gov, research sites |
| OpenAlex | Research articles by modality and author country, last 24 months | Manufacturing, treatment or clinical activity; phrase matches, not checked for accuracy |
| WHO prequalification lists | Manufacturing of prequalified medicines and APIs, by country; vaccine makers' home country or regulator | Capacity; products outside WHO's priority list; every site of a maker in the country counts, because they read one product page per maker. Company names come from every product page |
| EMA public assessment reports | The maker and country of the active substance, finished product or viral vector of an EU-authorised medicine, where the report names them | Scale, current output, or steps the report does not place. A site that only releases batches does not count |
| EMA product information, Annex II | Countries where the active substances of EU-authorised biologics are made, and the companies named as makers | Drug product, scale, current output, or anything about small molecules, oligonucleotides and radiopharmaceuticals |
| FDA drug labels (openFDA) | That a current US prescription label names a country as where a medicine is made or originates | Which manufacturing step, scale, or anything about medicines not sold in the US. Many labels name no country, so absence means nothing |
| EU agreements on GMP inspections (EMA, European Commission) and MHRA guidance | That the EU or the UK accepts a country's GMP inspections, for which products, and since when | How well any regulator inspects, whether a plant complies, or that other countries accept the same inspections |
| EMA medicine shortages (JSON) | That EMA lists a shortage as ongoing at EU level, and when the entry was last updated | Shortages handled only by a member country, which countries are short, or where the medicine is made |
| FDA drug shortages (openFDA) | That FDA lists a medicine and form as in shortage in the US, and since when | Shortages elsewhere, the cause, how many patients are affected, or where the medicine is made |
| FDA approvals (openFDA: Drugs@FDA joined to labels) | Prescription medicines approved in the US, by area named on the label | Availability or manufacturing. No vaccines, only some cell, gene and plasma products, and no medicines sold only as generics |
| FDA lists of licensed vaccines, and of approved cell and gene therapies | That the product is licensed in the US; for therapies, the area named in its label or on its FDA page | Availability, manufacturing, or that it is still sold: older vaccines stay on the list |
| EMA centrally authorised medicines | Medicines approved across the EU and EEA, by area | National authorisations, availability, delivery or manufacturing |
| FACT, JACIE, health-service lists | Centres designated or accredited for cell therapy | Patient throughput |
| MHRA lists of marketing authorisations granted (UK) | That a UK national licence was granted since 2014; the area is inferred from the ingredient | Whether the licence still stands, older or EU-wide licences, combinations, availability or manufacturing |
| HIRA medicine standard codes (South Korea) | Medicines with a current approval in South Korea, by area read from the ATC code | That sales are not suspended, availability, insurance cover or manufacturing |
| PMDA list of approved products (Japan) | New medicines and new uses approved since April 2004, by area read from the use the list states | Whether the approval still stands, generics, older approvals, availability or manufacturing |
| Ukraine's State Register of Medicines | Where the medicines sold in Ukraine are made, local or imported, when it states the production step | Scale, current output, makers that do not supply Ukraine, or who makes a biologic's active substance |
| Moldova's State Nomenclature of Medicines | That a firm in the country is the only maker listed for a medicine sold in Moldova | Which step the firm does (it may only release batches), scale, current output, or makers that do not supply Moldova |
| Singapore's list of registered therapeutic products | Where the medicines sold in Singapore are made, and that production is done there when the list says so | Scale, current output, makers that do not supply Singapore, or who makes a biologic's active substance |
| Azerbaijan's State Register of Medicines | That a firm in the country is the only maker listed for a medicine sold in Azerbaijan | Which step the firm does (it may only release batches), scale, current output, or makers that do not supply Azerbaijan |
| INVIMA's list of medicine codes (Colombia) | That a product sold in or exported from Colombia is licensed to be made there | Which firm does which step, scale, current output, or anything about makers in other countries |
| National approvals lists (Health Canada, Singapore's HSA, INVIMA in Colombia, Anvisa in Brazil, Ukraine's Ministry of Health, Moldova's AMDM, Azerbaijan's Ministry of Health, Swissmedic) | Medicines approved in that country, by area read from the ATC code, or from the drug class for Brazil | Availability, supply or manufacturing; every use a medicine is approved for |
| EFPIA W.A.I.T. | Availability of new medicines in Europe | Anything outside Europe |
| Medicines regulators' review reports (Japan's PMDA) | Where an approved product is made, when the report says so | Scale or current output |
| Company websites and trade press | That a company says it makes that type of product in the country | Independent confirmation |
| Regional GMP roadmaps (West African Health Organisation, UNIDO) | That makers were producing medicines when the plan was written | Current output |
| WHO regional office papers | Which countries make vaccines, as reported by WHO | Products, makers, scale or current output |
| Regulators' licence and GMP lists (Panama, Rwanda) | That a maker in the country holds a valid licence or certificate for that type of medicine | Scale or current output |
| News reports (national newspapers listed in `sources.csv`) | That an approval, plant or product was reported | The regulator's own decision, or current output |
| WHO country response reports | Services delivered with WHO or partner support, and medicines out of stock | Routine national provision |
| Company filings with the US SEC | What a company says it makes, and in which country | A regulator's decision, or independent confirmation. Capacity is quoted as the company states it |
| Annual reports of companies listed on other exchanges (Saudi Arabia) | What the company says it makes, and in which country | A regulator's decision, or independent confirmation |
| Peer-reviewed papers (MDPI and single journals listed in `sources.csv`) | What the authors report, at the paper's date | A regulator's decision; reviews may repeat older figures |
| Government country reports (Danish Immigration Service, UK Home Office) | Medicines in stock and services offered, as surveyed or compiled from hospital websites and other reports | National coverage, quality or patient numbers |
| Eurostat business statistics (pharmaceutical manufacturing, C21) | How many people and companies are in pharmaceutical manufacturing, and the value they add, in one year | Which products or modalities are made, capacity, or research done by firms counted under another activity |
| OECD industry figures (business research spending and jobs, C21) | What firms spent on pharmaceutical research, and how many people the industry employs, in one year | Which products are made or studied, capacity, or public research |
| OECD patent counts (international applications in pharmaceuticals and biotechnology) | How many applications named inventors living in the country, over five years | Whether the invention works, was used or is made there, who owns it, or applications filed only at a national office |
| WHO share of deaths by broad cause | WHO's estimate of what share of deaths had each broad cause, in one year | Need, illness that does not kill, or whether trials in a country serve its own patients |
| WHO NCD Country Capacity Survey | That a government reported a medicine or service as generally available in the public sector, in the survey year | Quality, reach, private provision, or that a "No" means absent |
| WHO routine statistics (GHO) | That vaccination, treatment for HIV, tuberculosis, malaria or hepatitis, or skilled care at birth was given in the country in the year stated | Quality, reach beyond the figure shown, or access for any one patient. Vaccination figures are WHO and UNICEF estimates; the rest are country reports or national figures WHO compiled |
| Eurostat operations | That an operation was done in a European country in the year stated, and how many | Waiting times, quality or reach; the disease, which is inferred from the operation. UK figures are not included |
| OECD health statistics | That a group of medicines was used, or an operation done, in the country in the year stated | Who got them, waiting times or quality; the disease, which is inferred; which products. Operations are left out where Eurostat has the same national return |
| COFEPRIS factory licence list (Mexico) | Licensed medicine lines in Mexico at the list's date | Which steps a line covers, or current output |
| Development bank, CHAI and South Centre reports | That a country has local medicine or vaccine makers, as reported | Products, stage or scale unless the summary says so |
| Transplant activity survey (LABMT, 12 countries) | Blood stem cell transplants done in 2022 | Use for blood cancers alone, or access since |
| Government news and agencies (Brazil, Argentina, Chile, Peru) | What the body says it opened, made or delivered | Independent confirmation |
| National medicine registers and market reports (Kosovo, Bosnia and Herzegovina, Moldova) | That a regulator names or counts domestic makers | Scale, dosage form unless stated, or current output |
| BACI trade data (CEPII) | Value and weight of pharma goods crossing borders, by partner and year, reconciled by CEPII from UN Comtrade reports | Manufacturing, availability or doses. Exports can include goods made elsewhere and passed through, and national figures can differ widely |
| World Bank population | People per country, to scale trial counts | Anything about capability |
| World Bank income groups | Which countries have similar national income, to choose what to compare with | Anything about capability, or income within a country |
| WHO service coverage index | General health-system context | Specialist or biotech capability |

## IHME Global Burden of Disease: blocked

Its free agreement asks the user to declare that they are not an employee of a for-profit entity. A non-commercial project does not remove that condition. It also bars hosting the datasets for others to download. Use WHO data for burden, or ask IHME for written permission.

## Known bias

ClinicalTrials.gov leans towards the US. China, India and much of MENA and Africa will look thinner than they are until ICTRP is added. The panel says so.
