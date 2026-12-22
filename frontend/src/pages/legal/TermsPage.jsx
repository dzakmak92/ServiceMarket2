import React from 'react';
import LegalPageLayout from './LegalPageLayout';
import LegalDoc, { pick, tocOf } from './LegalDoc';
import { TERMS } from './content/terms';
import { useLang } from '../../contexts/LangContext';
import { POLICY_VERSION, POLICY_DATE } from './policyVersion';

export default function TermsPage() {
  const { lang } = useLang();
  const doc = pick(TERMS, lang);
  return (
    <LegalPageLayout
      title={doc.title}
      version={POLICY_VERSION}
      lastUpdated={POLICY_DATE}
      toc={tocOf(doc)}
    >
      <LegalDoc doc={doc} />
    </LegalPageLayout>
  );
}
