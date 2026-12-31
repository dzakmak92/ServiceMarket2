/* The confirmation page of an e-mail consent (OptinConfirmPage): what
   each state says, and which state a failed request leaves. Plain module,
   so node --test reads it (optinState.test.mjs). */

const NEW_LINK = 'Wenn Sie E-Mails von uns möchten, antworten Sie einfach auf unsere E-Mail – dann schicken wir Ihnen einen neuen Link.';

export const OPTIN_TEXT = {
  invalid: ['Dieser Link ist nicht gültig', `Er wurde schon verwendet, durch einen neueren ersetzt oder nie ausgestellt. ${NEW_LINK}`],
  expired: ['Dieser Link ist abgelaufen', `Er galt nur für kurze Zeit. ${NEW_LINK}`],
  wrong_address: ['Dieser Link passt nicht mehr', 'Die Einwilligung gilt inzwischen für eine andere Adresse oder wurde zurückgenommen. Es wurde nichts bestätigt.'],
  confirmed: ['Danke – bestätigt', 'Ihre Einwilligung zu E-Mails ist bestätigt. Sie können sie jederzeit widerrufen, zum Beispiel über den Abmelde-Link in jeder E-Mail.'],
};

/* A reply that carries a state (404 invalid, 410 expired, 409 wrong
   address) is shown as that state; anything else (no connection, a server
   error) leaves the link as it was – a failed confirmation changes nothing –
   and offers to try again. */
export function stateOf(err) {
  return err?.response?.data?.state || 'error';
}

