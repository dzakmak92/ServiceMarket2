/* The company-register fields of Settings (migration 111) and which of them
   a country has. The same split as services/company_register.py prints. */
export const REGISTER_FIELDS = [
  'legal_form', 'register_seat', 'register_court', 'register_number', 'managing_directors'];

/** The five fields of a profile or a form as text, '' where nothing is set. */
export function registerValues(p) {
  return Object.fromEntries(REGISTER_FIELDS.map((k) => [k, p?.[k] || '']));
}

/** [field, label key, placeholder] in the order they are printed. */
export function registerInputs(country) {
  return country === 'DE' ? [
    ['legal_form', 'b4t_legal_form', 'GmbH'],
    ['register_seat', 'b4t_seat', 'Berlin'],
    ['register_court', 'b4t_court_de', 'Amtsgericht Charlottenburg'],
    ['register_number', 'b4t_num_de', 'HRB 12345'],
    ['managing_directors', 'b4t_directors', ''],
  ] : [
    ['legal_form', 'b4t_legal_form', 'GmbH'],
    ['register_seat', 'b4t_seat', 'Wien'],
    ['register_number', 'b4t_num_at', 'FN 123456a'],
    ['register_court', 'b4t_court_at', 'Handelsgericht Wien'],
  ];
}

/* The API's own limits (ProfilePatch), so a long entry stops at the field. */
export const REGISTER_MAX = {
  legal_form: 80, register_seat: 120, register_court: 120, register_number: 40,
  managing_directors: 300,
};
