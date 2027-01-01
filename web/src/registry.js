// Links from a trial count to the trials themselves, on ClinicalTrials.gov's own search page.
import { esc } from './text.js';

// The same rules as pipelines/ctgov.py: open interventional trials that test a medicine. So a country's total matches the search.
const SAME = ['AREA[StudyType]INTERVENTIONAL', 'AREA[OverallStatus](RECRUITING OR NOT_YET_RECRUITING OR ENROLLING_BY_INVITATION OR ACTIVE_NOT_RECRUITING)', 'AREA[InterventionType](DRUG OR BIOLOGICAL OR GENETIC OR COMBINATION_PRODUCT)'];
// The registry cannot run our keyword rules, so these are plain searches for the same subject. Checked on 1 January 2027 against our counts
// for the United States and the United Kingdom. Subjects where a plain search finds under half of ours have no link.
const WORDS = {
  'modality/peptide': 'peptide OR semaglutide OR tirzepatide OR liraglutide OR exenatide OR teriparatide OR octreotide OR leuprolide OR oxytocin',
  'modality/mab_mamm': 'ipilimumab OR cetuximab OR obinutuzumab OR blinatumomab OR isatuximab OR pertuzumab OR ramucirumab OR dupilumab OR cemiplimab OR ivonescimab OR amivantamab OR denosumab OR risankizumab OR teclistamab OR epcoritamab OR glofitamab OR etanercept OR aflibercept OR monoclonal antibody OR bispecific antibody OR pembrolizumab OR nivolumab OR bevacizumab OR trastuzumab OR rituximab OR atezolizumab OR daratumumab OR durvalumab',
  'modality/adc': 'antibody-drug conjugate OR vedotin OR deruxtecan OR govitecan OR emtansine',
  'modality/vaccine': 'vaccine',
  'modality/radio': 'lutetium OR actinium OR gallium OR zirconium OR I-131 OR 64Cu OR PSMA OR DOTATATE OR fluoroestradiol OR radioligand OR radiopharmaceutical OR 177Lu OR 68Ga OR 225Ac OR 18F-PSMA OR 131I',
  'area/haem_onc': 'leukemia OR lymphoma OR myeloma OR myelodysplastic OR myelofibrosis',
  'area/solid_onc': 'cancer OR carcinoma OR sarcoma OR melanoma OR glioma OR solid tumor',
  'area/infect': 'infection OR HIV OR tuberculosis OR malaria OR hepatitis B OR COVID-19 OR influenza OR sepsis',
  'area/cardio': 'heart disease OR hypertension OR stroke OR coronary OR atrial fibrillation OR thrombosis',
  'area/metabolic': 'diabetes OR obesity OR dyslipidemia OR thyroid disease OR metabolic disease',
  'area/neuro': 'epilepsies OR seizures OR "cognitive impairment" OR ALS OR "spinal muscular atrophy" OR headache OR "myasthenia gravis" OR ataxia OR huntington OR delirium OR neuromyelitis OR alzheimer OR parkinson OR epilepsy OR multiple sclerosis OR migraine OR dementia OR neuropathy',
  'area/mental': '"major depressive disorder" OR "opioid use disorder" OR "alcohol use disorder" OR "substance use" OR psychosis OR PTSD OR ADHD OR insomnia OR smoking OR "cocaine use" OR depression OR schizophrenia OR bipolar OR anxiety OR addiction',
  'area/resp': 'asthma OR COPD OR pulmonary fibrosis OR respiratory failure',
  'area/immuno': '"lupus nephritis" OR "atopic dermatitis" OR spondyloarthritis OR "inflammatory bowel disease" OR "psoriatic arthritis" OR autoimmune OR vasculitis OR "systemic sclerosis" OR urticaria OR "food allergy" OR "graft vs host disease" OR "graft-versus-host disease" OR rheumatoid arthritis OR psoriasis OR lupus OR crohn OR ulcerative colitis OR dermatitis',
  'area/ophth': 'macular degeneration OR glaucoma OR cataract OR uveitis OR dry eye OR myopia OR retinopathy',
  'area/renal': 'kidney disease OR kidney failure OR glomerulonephritis OR kidney transplant',
  'area/maternal': 'pregnancy OR preterm OR postpartum OR labor OR cesarean OR preeclampsia',
  'area/gastro': 'cirrhosis OR fatty liver OR gastritis OR reflux OR pancreatitis OR constipation OR irritable bowel',
};
const FIELD = { modality: 'InterventionName', area: 'Condition' };

const search = (name, more = []) => `https://clinicaltrials.gov/search?${new URLSearchParams({ term: [`AREA[LocationCountry]"${name}"`, ...SAME, ...more].join(' AND ') })}`;
const link = (url, text) => `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(text)}</a>`;

// All open trials here. New trials since our date make the search's count a little higher.
export const allTrials = (c) => (c.registry_name && c.trials?.total ? `<p>${link(search(c.registry_name), 'Open these trials on ClinicalTrials.gov')}. The search is live, so its count can differ from ours.</p>` : '');
// Trials of one modality or in one area: `key` is modality/adc or area/cardio.
export const someTrials = (c, key) => {
  const [group, item] = key.split('/'), words = WORDS[`${group}/${item}`];
  return c.registry_name && words ? `<p>${link(search(c.registry_name, [`AREA[${FIELD[group]}](${words})`]), 'Search ClinicalTrials.gov for trials like these')}. Its matching is simpler than ours, so it finds most of them, not all.</p>` : '';
};
