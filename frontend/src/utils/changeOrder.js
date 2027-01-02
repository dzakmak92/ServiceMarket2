/** A Nachtrag's stored number as a person reads it: CO-01 → "Nachtrag 1".
    Any other numbering is shown as it is. */
export const coNo = (number) => (/^CO-0*(\d+)$/i.exec(number || '') || [])[1] || number || '';
export const coName = (number, t) => (coNo(number) !== (number || '') ? t('qf_co_n', { n: coNo(number) }) : number || '');
