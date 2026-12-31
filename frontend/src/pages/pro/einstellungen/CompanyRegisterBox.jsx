import React from 'react';
import { SetBox, Field, FormGrid } from './ui';
import { REGISTER_MAX, registerInputs } from './registerFields';

/** Firmenbuch / Handelsregister details, all optional (migration 111).
 *  Saved with the rest of the page; printed only when filled in. */
export default function CompanyRegisterBox({ t, form, setPro, country }) {
  return (
    <SetBox title={t('b4t_reg_title')} testid="company-register-box">
      <p className="text-[13px] leading-[18px] text-ink-muted -mt-1 mb-3">{t('b4t_reg_help')}</p>
      <FormGrid>
        {registerInputs(country).map(([key, label, ph]) => (
          <Field key={key} label={t(label)} htmlFor={`rse-${key}`}
                 span={key === 'managing_directors' ? 2 : undefined}>
            <input id={`rse-${key}`} value={form[key]} onChange={setPro(key)} placeholder={ph}
                   maxLength={REGISTER_MAX[key]} className="sm-input" data-testid={`register-${key}`} />
          </Field>
        ))}
      </FormGrid>
    </SetBox>
  );
}
