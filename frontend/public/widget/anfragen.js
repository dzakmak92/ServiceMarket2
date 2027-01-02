/*!
 * ServiceMarket Anfragen-Rechner (embeddable instant price + enquiry widget)
 *
 * Usage on any website:
 *   <div data-sm-rechner="PUBLIC_KEY"></div>
 *   <script src="https://servicemarket.at/widget/anfragen.js" async></script>
 *
 * Optional attributes on the div:
 *   data-lang="en"          English instead of German
 *   data-api="https://…"    API origin (default: the origin this script was loaded from)
 *   data-name / data-tel / data-mail   the Betrieb's public contact, shown when the
 *                           widget cannot load (put into the snippet by the app)
 *
 * What it shows follows the Betrieb's setting (config `mode`): the instant-price
 * calculator, a plain contact form (no Leistung, no price), or both: then the
 * job list offers "just send a message" for work it does not list.
 *
 * Everything renders inside a Shadow DOM, so the host page's CSS cannot reach
 * the widget and the widget's CSS cannot reach the page. Requests are CORS
 * "simple requests" only: GET without custom headers, POST with a text/plain
 * JSON body, never cookies. Dependency-free, ES2017.
 */
(function () {
  'use strict';

  if (window.SMRechner && window.SMRechner.version) {
    // The snippet is on the page twice: the first copy does the work.
    window.SMRechner.scan();
    return;
  }

  /* The API lives where this script was loaded from. currentScript is only
     set while the script first runs, so it is read now. */
  var SCRIPT_ORIGIN = (function () {
    var s = document.currentScript;
    if (!s || !s.src) {
      var all = document.getElementsByTagName('script');
      for (var i = all.length - 1; i >= 0; i--) {
        if (/\/widget\/anfragen\.js(\?|#|$)/.test(all[i].src || '')) { s = all[i]; break; }
      }
    }
    try { return new URL(s.src, window.location.href).origin; } catch (e) { return window.location.origin; }
  })();

  var TURNSTILE_SRC = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
  var CACHE_PREFIX = 'sm-rechner:';
  /* The word in the consent text that links to the privacy policy. */
  var PRIVACY_WORD = { de: 'datenschutzerklärung', en: 'privacy policy' };

  /* ------------------------------------------------------------------ text */

  var TEXT = {
    de: {
      steps: ['Leistung', 'Angaben', 'Preis', 'Kontakt'],
      step_of: 'Schritt {n} von {m}',
      progress: 'Fortschritt',
      default_headline: 'Was kostet Ihr Vorhaben?',
      default_sub: 'Ein paar kurze Fragen – dann sehen Sie sofort eine unverbindliche Preisschätzung.',
      loading: 'Wird geladen …',
      pick_title: 'Welche Arbeit steht an?',
      pick_hint: 'Wählen Sie die passende Leistung.',
      search: 'Leistung suchen',
      search_ph: 'Suchen, z. B. Fassade',
      no_match: 'Keine passende Leistung gefunden. Versuchen Sie ein anderes Wort.',
      question_of: 'Frage {n} von {m}',
      next: 'Weiter',
      back: 'Zurück',
      skip: 'Weiß ich nicht – überspringen',
      yes: 'Ja',
      no: 'Nein',
      number_ph: 'Zahl eingeben',
      example_ph: 'z. B. {v}',
      year_ph: 'z. B. 1975',
      bad_number: 'Bitte eine Zahl eingeben, zum Beispiel 25.',
      bad_year: 'Bitte eine Jahreszahl eingeben, zum Beispiel 1975.',
      too_small: 'Bitte eine Zahl ab {min} eingeben.',
      too_big: 'Bitte eine Zahl bis {max} eingeben.',
      need_answer: 'Bitte eine Antwort wählen oder eingeben.',
      calculating: 'Preis wird berechnet …',
      result_title: 'Ihre unverbindliche Schätzung',
      incl_vat: 'inkl. USt',
      includes: 'Darin enthalten',
      disclaimer: 'Unverbindliche Schätzung – der genaue Preis folgt nach Besichtigung bzw. im Angebot.',
      visit_title: 'Preis nach Besichtigung',
      visit_body: 'Für diese Angaben lässt sich der Preis nicht seriös vorab schätzen. Senden Sie Ihre Anfrage – {biz} sieht sich das an und meldet sich mit einem Preis.',
      send_inquiry: 'Anfrage senden',
      other_job: 'Andere Leistung wählen',
      contact_title: 'Wohin dürfen wir uns melden?',
      contact_hint: 'Ihre Anfrage geht direkt an {biz}. Felder mit * bitte ausfüllen.',
      name: 'Name',
      email: 'E-Mail',
      phone: 'Telefon',
      email_or_phone: 'E-Mail oder Telefon – eines davon genügt.',
      street: 'Straße und Hausnummer',
      zip: 'PLZ',
      city: 'Ort',
      address: 'Wo soll gearbeitet werden? (freiwillig)',
      message: 'Nachricht',
      message_ph: 'z. B. Wunschtermin oder Besonderheiten',
      optional: 'freiwillig',
      consent_default: 'Ich bin einverstanden, dass {biz} meine Angaben erhält, um meine Anfrage zu bearbeiten. ServiceMarket verarbeitet die Daten im Auftrag von {biz}.',
      privacy: 'Datenschutzerklärung',
      submit: 'Anfrage absenden',
      sending: 'Wird gesendet …',
      err_name: 'Bitte geben Sie Ihren Namen an.',
      err_contact: 'Bitte geben Sie eine E-Mail-Adresse oder Telefonnummer an.',
      err_email: 'Diese E-Mail-Adresse sieht nicht vollständig aus.',
      err_phone: 'Bitte eine gültige Telefonnummer angeben, z. B. 0664 123 45 67.',
      err_consent: 'Bitte stimmen Sie zu, damit Ihre Anfrage bearbeitet werden darf.',
      err_turnstile: 'Bitte bestätigen Sie kurz, dass Sie kein Roboter sind.',
      err_ts_wait: 'Die Sicherheitsprüfung lädt noch. Bitte einen Moment warten und dann noch einmal senden.',
      err_ts_failed: 'Die Sicherheitsprüfung konnte nicht geladen werden – etwa wegen eines Werbeblockers oder einer gestörten Verbindung. Ohne sie kann die Anfrage hier nicht gesendet werden.',
      err_ts_failed_hint: 'Bitte laden Sie die Seite neu oder versuchen Sie es später noch einmal.',
      err_captcha: 'Die Sicherheitsprüfung hat nicht geklappt. Bitte bestätigen Sie sie erneut und senden Sie noch einmal.',
      ts_retry: 'Sicherheitsprüfung neu laden',
      err_fix: 'Bitte prüfen Sie die markierten Felder.',
      thanks_title: 'Danke, Ihre Anfrage ist angekommen!',
      thanks_title_named: 'Danke, {name} – Ihre Anfrage ist angekommen!',
      thanks_body: '{biz} meldet sich bei Ihnen, um die Details zu klären.',
      reference: 'Ihre Anfragenummer',
      thanks_photos: 'Damit es schneller geht, halten Sie diese Fotos bereit:',
      your_estimate: 'Ihre Schätzung',
      rough_label: 'Grober Richtwert',
      rough_visit: 'Der genaue Preis steht erst nach einer Besichtigung fest.',
      price_visit: 'Preis nach Besichtigung',
      restart: 'Neue Berechnung starten',
      phone_l: 'Telefon',
      email_l: 'E-Mail',
      reach: 'So erreichen Sie {biz} direkt:',
      reach_q: 'Fragen? {biz} direkt erreichen:',
      err_unavailable: 'Der Rechner ist derzeit nicht verfügbar.',
      err_unavailable_hint: 'Bitte nehmen Sie direkt Kontakt mit dem Betrieb auf.',
      err_job_gone: 'Diese Leistung kann hier gerade nicht berechnet werden.',
      err_network: 'Die Verbindung hat gerade nicht geklappt. Bitte prüfen Sie Ihre Internetverbindung und versuchen Sie es noch einmal.',
      err_rate: 'Gerade kamen zu viele Anfragen auf einmal. Bitte versuchen Sie es in {wait} noch einmal.',
      wait_few: 'ein paar Minuten',
      wait_min: 'etwa {n} Minuten',
      wait_one: 'etwa einer Minute',
      wait_hour: 'etwa einer Stunde',
      wait_hours: 'etwa {n} Stunden',
      err_server: 'Da ist etwas schiefgegangen. Bitte versuchen Sie es gleich noch einmal.',
      err_estimate: 'Der Preis konnte gerade nicht berechnet werden.',
      err_estimate_hint: 'Sie können Ihre Anfrage trotzdem senden – der Betrieb meldet sich mit einem Preis.',
      send_anyway: 'Anfrage ohne Preis senden',
      retry: 'Nochmal versuchen',
      powered: 'Preisrechner · ServiceMarket',
      calculator: 'Preisrechner',
      opens_new: '(öffnet in neuem Fenster)',
      c_headline: 'Schreiben Sie uns',
      c_sub: 'Ihre Nachricht geht direkt an {biz}. Felder mit * bitte ausfüllen.',
      c_message: 'Ihre Nachricht',
      c_message_ph: 'Worum geht es? z. B. Art der Arbeit, Ort, Wunschtermin',
      c_message_left: 'Noch {n} Zeichen',
      c_zip: 'PLZ des Einsatzorts',
      c_submit: 'Nachricht senden',
      c_powered: 'Kontaktformular · ServiceMarket',
      c_form: 'Kontaktformular',
      c_other: 'Ihre Arbeit ist nicht dabei? Nachricht senden',
      c_restart: 'Neue Nachricht schreiben',
      c_thanks_body: '{biz} meldet sich bei Ihnen.',
      err_message: 'Bitte schreiben Sie kurz, worum es geht.',
      err_message_long: 'Die Nachricht ist zu lang – höchstens {max} Zeichen.',
      err_zip: 'Bitte eine gültige Postleitzahl angeben, z. B. 1100.',
      err_form_unavailable: 'Das Kontaktformular ist derzeit nicht verfügbar.',
      // Mode not known yet (first visit, /config not answered): no price or
      // calculator wording, the Betrieb may have chosen to show no prices.
      n_form: 'Anfrageformular',
      n_powered: 'ServiceMarket',
      err_unavailable_any: 'Das Formular ist derzeit nicht verfügbar.'
    },
    en: {
      steps: ['Service', 'Details', 'Price', 'Contact'],
      step_of: 'Step {n} of {m}',
      progress: 'Progress',
      default_headline: 'What will your project cost?',
      default_sub: 'A few quick questions – then you see a non-binding price estimate right away.',
      loading: 'Loading …',
      pick_title: 'What work do you need?',
      pick_hint: 'Choose the service that fits.',
      search: 'Search services',
      search_ph: 'Search, e.g. facade',
      no_match: 'No matching service found. Try another word.',
      question_of: 'Question {n} of {m}',
      next: 'Next',
      back: 'Back',
      skip: 'I don’t know – skip',
      yes: 'Yes',
      no: 'No',
      number_ph: 'Enter a number',
      example_ph: 'e.g. {v}',
      year_ph: 'e.g. 1975',
      bad_number: 'Please enter a number, for example 25.',
      bad_year: 'Please enter a year, for example 1975.',
      too_small: 'Please enter a number of at least {min}.',
      too_big: 'Please enter a number up to {max}.',
      need_answer: 'Please choose or enter an answer.',
      calculating: 'Calculating your price …',
      result_title: 'Your non-binding estimate',
      incl_vat: 'incl. VAT',
      includes: 'What is included',
      disclaimer: 'Non-binding estimate – the exact price follows after a site visit or in the quote.',
      visit_title: 'Price after a site visit',
      visit_body: 'For these details the price cannot be estimated reliably in advance. Send your enquiry – {biz} will take a look and get back to you with a price.',
      send_inquiry: 'Send enquiry',
      other_job: 'Choose another service',
      contact_title: 'How can we reach you?',
      contact_hint: 'Your enquiry goes straight to {biz}. Fields marked * are required.',
      name: 'Name',
      email: 'E-mail',
      phone: 'Phone',
      email_or_phone: 'E-mail or phone – one of them is enough.',
      street: 'Street and number',
      zip: 'Postcode',
      city: 'Town',
      address: 'Where is the work? (optional)',
      message: 'Message',
      message_ph: 'e.g. preferred date or anything special',
      optional: 'optional',
      consent_default: 'I agree that {biz} receives my details to handle my enquiry. ServiceMarket processes the data on behalf of {biz}.',
      privacy: 'Privacy policy',
      submit: 'Send enquiry',
      sending: 'Sending …',
      err_name: 'Please enter your name.',
      err_contact: 'Please enter an e-mail address or a phone number.',
      err_email: 'This e-mail address does not look complete.',
      err_phone: 'Please enter a valid phone number, e.g. +43 664 123 45 67.',
      err_consent: 'Please agree so that your enquiry may be handled.',
      err_turnstile: 'Please confirm quickly that you are not a robot.',
      err_ts_wait: 'The security check is still loading. Please wait a moment and send again.',
      err_ts_failed: 'The security check could not be loaded – an ad blocker or a broken connection may be the cause. Without it the enquiry cannot be sent from here.',
      err_ts_failed_hint: 'Please reload the page or try again later.',
      err_captcha: 'The security check did not work. Please confirm it again and send once more.',
      ts_retry: 'Reload the security check',
      err_fix: 'Please check the marked fields.',
      thanks_title: 'Thank you, your enquiry has arrived!',
      thanks_title_named: 'Thank you, {name} – your enquiry has arrived!',
      thanks_body: '{biz} will get in touch with you to clarify the details.',
      reference: 'Your reference',
      thanks_photos: 'To speed things up, have these photos ready:',
      your_estimate: 'Your estimate',
      rough_label: 'Rough guide price',
      rough_visit: 'The exact price can only be set after a site visit.',
      price_visit: 'Price after a site visit',
      restart: 'Start a new estimate',
      phone_l: 'Phone',
      email_l: 'E-mail',
      reach: 'Reach {biz} directly:',
      reach_q: 'Questions? Reach {biz} directly:',
      err_unavailable: 'The calculator is not available at the moment.',
      err_unavailable_hint: 'Please contact the business directly.',
      err_job_gone: 'This service cannot be calculated here right now.',
      err_network: 'The connection did not work just now. Please check your internet connection and try again.',
      err_rate: 'Too many requests at once. Please try again in {wait}.',
      wait_few: 'a few minutes',
      wait_min: 'about {n} minutes',
      wait_one: 'about a minute',
      wait_hour: 'about an hour',
      wait_hours: 'about {n} hours',
      err_server: 'Something went wrong. Please try again shortly.',
      err_estimate: 'The price could not be calculated just now.',
      err_estimate_hint: 'You can still send your enquiry – the business will get back to you with a price.',
      send_anyway: 'Send enquiry without a price',
      retry: 'Try again',
      powered: 'Price calculator · ServiceMarket',
      calculator: 'Price calculator',
      opens_new: '(opens in a new window)',
      c_headline: 'Write to us',
      c_sub: 'Your message goes straight to {biz}. Fields marked * are required.',
      c_message: 'Your message',
      c_message_ph: 'What is it about? e.g. type of work, place, preferred date',
      c_message_left: '{n} characters left',
      c_zip: 'Postcode of the site',
      c_submit: 'Send message',
      c_powered: 'Contact form · ServiceMarket',
      c_form: 'Contact form',
      c_other: 'Your work is not listed? Send a message',
      c_restart: 'Write a new message',
      c_thanks_body: '{biz} will get in touch with you.',
      err_message: 'Please write briefly what it is about.',
      err_message_long: 'The message is too long – at most {max} characters.',
      err_zip: 'Please enter a valid postcode, e.g. 1100.',
      err_form_unavailable: 'The contact form is not available at the moment.',
      n_form: 'Enquiry form',
      n_powered: 'ServiceMarket',
      err_unavailable_any: 'The form is not available at the moment.'
    }
  };

  var UNITS = {
    de: { m2: 'm²', m3: 'm³', lfm: 'lfm', m: 'm', stk: 'Stück', st: 'Stück', h: 'Std.', kg: 'kg', t: 't', psch: '', jahr: '' },
    en: { m2: 'm²', m3: 'm³', lfm: 'm', m: 'm', stk: 'pcs', st: 'pcs', h: 'h', kg: 'kg', t: 't', psch: '', jahr: '' }
  };

  /* A value that already ends in "." (a business called "Strom e.U.") does
     not get a second full stop from the sentence around it. */
  function fmt(s, vars) {
    return String(s).replace(/\{(\w+)\}(\.?)/g, function (_, k, dot) {
      var v = vars && vars[k] != null ? String(vars[k]) : '';
      return v + (dot && /\.$/.test(v) ? '' : dot);
    });
  }

  /* --------------------------------------------------------------- helpers */

  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        var v = attrs[k];
        if (v == null || v === false) return;
        if (k === 'class') n.className = v;
        else if (k === 'text') n.textContent = v;
        else if (k.slice(0, 2) === 'on' && typeof v === 'function') n.addEventListener(k.slice(2), v);
        else if (k === 'value') n.value = v;
        else if (k === 'checked') n.checked = !!v;
        else n.setAttribute(k, v === true ? '' : String(v));
      });
    }
    if (kids != null) {
      (Array.isArray(kids) ? kids : [kids]).forEach(function (c) {
        if (c == null || c === false) return;
        n.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
      });
    }
    return n;
  }

  function svg(path, cls) {
    var ns = 'http://www.w3.org/2000/svg';
    var s = document.createElementNS(ns, 'svg');
    s.setAttribute('viewBox', '0 0 24 24');
    s.setAttribute('aria-hidden', 'true');
    s.setAttribute('focusable', 'false');
    if (cls) s.setAttribute('class', cls);
    var p = document.createElementNS(ns, 'path');
    p.setAttribute('d', path);
    s.appendChild(p);
    return s;
  }
  var ICON_CHEVRON = 'M9 6l6 6-6 6';
  var ICON_BACK = 'M15 6l-6 6 6 6';
  var ICON_CHECK = 'M5 12.5l4.2 4.2L19 7';
  var ICON_SEARCH = 'M10.5 4a6.5 6.5 0 110 13 6.5 6.5 0 010-13zM15.5 15.5L20 20';
  var ICON_INFO = 'M12 3a9 9 0 110 18 9 9 0 010-18zM12 11v5M12 8h.01';
  var ICON_VISIT = 'M3 11l9-7 9 7M5 10v10h14V10M10 20v-5h4v5';

  function hexToRgb(hex) {
    var m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(hex || '').trim());
    if (!m) return null;
    var h = m[1];
    if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
    return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
  }
  function luminance(rgb) {
    var c = rgb.map(function (v) {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  }
  /* The accent fills the primary button and marks the chosen answer. A light
     brand colour would leave white text unreadable, so the text on it follows
     the contrast, and the accent used for lines and links is darkened until
     it reads on white. */
  function accentVars(hex) {
    var rgb = hexToRgb(hex) || [30, 64, 90];
    var onAcc = luminance(rgb) > 0.4 ? '#14181d' : '#ffffff';
    var ink = rgb.slice();
    for (var g = 0; g < 24 && luminance(ink) > 0.16; g++) {
      ink = ink.map(function (v) { return Math.round(v * 0.86); });
    }
    var rgba = function (c, a) { return 'rgba(' + c.join(',') + ',' + a + ')'; };
    return '--acc:rgb(' + rgb.join(',') + ');--acc-on:' + onAcc + ';--acc-ink:rgb(' + ink.join(',') +
      ');--acc-soft:' + rgba(rgb, 0.08) + ';--acc-line:' + rgba(ink, 0.28) + ';--acc-ring:' + rgba(ink, 0.4) + ';';
  }

  function parseNum(s) {
    var t = String(s == null ? '' : s).trim().replace(/\s/g, '');
    if (!t) return null;
    // "1.250,5" and "12,5" (German) as well as "1,250.5" and "12.5".
    if (t.indexOf(',') >= 0 && t.indexOf('.') >= 0) {
      t = t.lastIndexOf(',') > t.lastIndexOf('.') ? t.replace(/\./g, '').replace(',', '.') : t.replace(/,/g, '');
    } else if (t.indexOf(',') >= 0) {
      t = t.replace(',', '.');
    } else if (/^\d{1,3}(\.\d{3})+$/.test(t)) {
      // Dots in groups of three are thousands: "1.250" m² is 1250, as in
      // src/utils/number.js and the server's parse_number.
      t = t.replace(/\./g, '');
    }
    if (!/^-?\d*\.?\d+$/.test(t)) return NaN;
    return Number(t);
  }

  function uuid() {
    try { if (window.crypto && window.crypto.randomUUID) return window.crypto.randomUUID(); } catch (e) { /* insecure context */ }
    var b = new Uint8Array(16);
    if (window.crypto && window.crypto.getRandomValues) window.crypto.getRandomValues(b);
    else for (var i = 0; i < 16; i++) b[i] = Math.floor(Math.random() * 256);
    b[6] = (b[6] & 15) | 64;
    b[8] = (b[8] & 63) | 128;
    var h = Array.prototype.map.call(b, function (x) { return (x + 256).toString(16).slice(1); }).join('');
    return h.slice(0, 8) + '-' + h.slice(8, 12) + '-' + h.slice(12, 16) + '-' + h.slice(16, 20) + '-' + h.slice(20);
  }

  function cacheGet(key) {
    try { var v = window.localStorage.getItem(CACHE_PREFIX + key); return v ? JSON.parse(v) : null; } catch (e) { return null; }
  }
  function validMode(m) {
    return m === 'calculator' || m === 'contact' || m === 'both' ? m : null;
  }
  function cacheSet(key, val) {
    try { window.localStorage.setItem(CACHE_PREFIX + key, JSON.stringify(val)); } catch (e) { /* private mode */ }
  }

  function normOptions(opts) {
    return (opts || []).map(function (o) {
      if (Array.isArray(o)) return { value: o[0], label: o[1] != null ? String(o[1]) : String(o[0]) };
      if (o && typeof o === 'object') {
        var v = o.value != null ? o.value : o.key;
        return { value: v, label: String(o.label || o.label_de || v) };
      }
      return { value: o, label: String(o) };
    }).filter(function (o) { return o.value != null && o.value !== ''; });
  }

  /* The questions as GET /jobs/{key} sends them: the app's own lead form
     (catalogue_ui.lead_form → `buyer_questions`, options {value, label}) or
     the calculator survey (`form`, options [value, label]); both are read.
     Types: choice, bool, number, plus text and multi for safety. */
  function normQuestions(data) {
    var list = (data && (data.questions || data.buyer_questions || data.form)) || [];
    return list.filter(function (q) { return q && q.key; }).map(function (q) {
      var type = String(q.type || 'choice').toLowerCase();
      if (/^(boolean|yesno|yes_no|checkbox)$/.test(type)) type = 'bool';
      if (/^(select|radio|enum|single)$/.test(type)) type = 'choice';
      if (/^(int|integer|float|decimal|numeric)$/.test(type)) type = 'number';
      if (/^(multichoice|multiselect|multi_choice|checkboxes)$/.test(type)) type = 'multi';
      if (/^(string|textarea)$/.test(type)) type = 'text';
      var options = normOptions(q.options);
      if ((type === 'choice' || type === 'multi') && !options.length) type = 'text';
      return {
        key: String(q.key),
        type: type,
        label: String(q.label || q.label_de || q.key),
        help: q.help || q.hint || '',
        unit: q.unit || '',
        options: options,
        min: q.min != null && isFinite(Number(q.min)) ? Number(q.min) : null,
        max: q.max != null && isFinite(Number(q.max)) ? Number(q.max) : null,
        required: q.required === true,
        placeholder: q.placeholder || '',
        // What the Betrieb assumes when unanswered: a placeholder, never a prefilled answer.
        dflt: (typeof q['default'] === 'number' || typeof q['default'] === 'string') ? q['default'] : null
      };
    });
  }

  var STYLE = [
    ':host{display:block}',
    '.w{all:initial;display:block;box-sizing:border-box;position:relative;width:100%;max-width:620px;margin:0 auto;',
    'font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,"Noto Sans",sans-serif;',
    'font-size:16px;line-height:1.5;color:#1b2128;background:#fff;border:1px solid #e1e4e8;border-radius:18px;',
    'padding:20px 16px 12px;text-align:left;-webkit-text-size-adjust:100%;text-size-adjust:100%;',
    '-webkit-font-smoothing:antialiased;overflow-wrap:break-word}',
    '.w *,.w *::before,.w *::after{box-sizing:border-box}',
    '@media (min-width:480px){.w{padding:26px 28px 14px}}',
    '.w :focus{outline:none}',
    '.w :focus-visible{outline:3px solid var(--acc-ring);outline-offset:2px}',
    'h2,h3,p,ol,ul,li,fieldset,legend{margin:0;padding:0}',
    'ol,ul{list-style:none}',
    'fieldset{border:0;min-width:0}',
    'button,input,textarea{font:inherit;color:inherit;margin:0;letter-spacing:normal}',
    'button{cursor:pointer;-webkit-tap-highlight-color:transparent}',
    'button:disabled{cursor:default}',
    'a{color:var(--acc-ink);text-decoration:underline;text-underline-offset:2px}',
    'svg{display:block}',
    '.hd{margin-bottom:16px}',
    '.biz{font-size:13px;font-weight:600;letter-spacing:.03em;color:#5b6470;text-transform:uppercase}',
    '.hl{font-size:21px;line-height:1.25;font-weight:700;color:#14181d;margin-top:2px}',
    '@media (min-width:480px){.hl{font-size:23px}}',
    '.sub{font-size:15px;color:#4a535e;margin-top:6px}',
    /* step indicator */
    '.steps{margin:0 0 20px}',
    '.steps-t{display:flex;justify-content:space-between;align-items:baseline;gap:8px;font-size:13px;color:#5b6470;margin-bottom:8px}',
    '.steps-t b{color:#14181d;font-weight:650}',
    '.bar{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}',
    '.bar span{display:block;height:6px;border-radius:99px;background:#e6e9ed}',
    '.bar span.on{background:var(--acc)}',
    '.steps-l{display:none}',
    '@media (min-width:480px){.steps-l{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:6px;font-size:12px;color:#7a838e}.steps-l .on{color:#14181d;font-weight:600}}',
    /* step body */
    '.h{font-size:20px;line-height:1.3;font-weight:700;color:#14181d}',
    '.hint{font-size:15px;color:#4a535e;margin-top:6px}',
    '.ctx{font-size:13px;color:#5b6470;margin-bottom:8px;display:flex;justify-content:space-between;gap:4px 12px;flex-wrap:wrap}',
    '.ctx span:first-child{font-weight:600;color:#3b434c}',
    '.qbar{height:4px;border-radius:99px;background:#eef0f3;margin-bottom:16px;overflow:hidden}',
    '.qbar i{display:block;height:100%;background:var(--acc);border-radius:99px;transition:width .25s ease}',
    '.list{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;margin-top:16px}',
    '.grp{font-size:13px;font-weight:650;color:#5b6470;margin:10px 0 -2px}',
    '.opt{display:flex;align-items:center;gap:12px;width:100%;min-height:56px;padding:12px 14px;border:1.5px solid #d6dae0;',
    'border-radius:14px;background:#fff;text-align:left;font-size:16px;line-height:1.35;color:#1b2128;transition:border-color .15s,background-color .15s}',
    '.opt:hover{border-color:#a9b1bb;background:#fafbfc}',
    '.opt[aria-pressed="true"]{border-color:var(--acc-ink);background:var(--acc-soft);font-weight:600}',
    '.opt .lbl{flex:1;min-width:0;overflow-wrap:anywhere}',
    '.opt .chev{width:20px;height:20px;flex:none;fill:none;stroke:#8a929c;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}',
    '.dot{flex:none;width:22px;height:22px;border-radius:50%;border:2px solid #aeb6bf;display:flex;align-items:center;justify-content:center;background:#fff}',
    '.opt[aria-pressed="true"] .dot{border-color:var(--acc-ink);background:var(--acc)}',
    '.dot svg{width:14px;height:14px;fill:none;stroke:var(--acc-on);stroke-width:3;stroke-linecap:round;stroke-linejoin:round;opacity:0}',
    '.opt[aria-pressed="true"] .dot svg{opacity:1}',
    '.sq{border-radius:6px}',
    '.yn{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:16px}',
    '.yn .opt{justify-content:center;font-weight:600;min-height:60px}',
    /* fields */
    '.fld{display:block;margin-top:16px}',
    '.lab,.fld>label{display:block;font-size:15px;font-weight:600;color:#1b2128;margin-bottom:6px}',
    '.opt-t{font-weight:400;color:#69727d;font-size:14px}',
    '.in{display:flex;align-items:stretch;border:1.5px solid #c5cbd3;border-radius:12px;background:#fff;overflow:hidden}',
    '.in:focus-within{border-color:var(--acc-ink);box-shadow:0 0 0 3px var(--acc-line)}',
    '.in.bad{border-color:#b42318}',
    '.in input,.in textarea{flex:1;min-width:0;width:100%;border:0;background:transparent;padding:12px 14px;font-size:16px;line-height:1.4;color:#1b2128;-webkit-appearance:none;appearance:none;border-radius:0}',
    '.in input:focus-visible,.in textarea:focus-visible{outline:none}',
    '.in input::placeholder,.in textarea::placeholder{color:#8a929c;opacity:1}',
    '.in textarea{min-height:92px;resize:vertical;display:block}',
    '.in .u{display:flex;align-items:center;padding:0 14px;color:#3b434c;background:#f4f5f7;border-left:1px solid #e1e4e8;font-size:16px;font-weight:600;white-space:nowrap}',
    '.big input{font-size:22px;font-weight:600;padding:13px 16px}',
    '.err{display:block;color:#b42318;font-size:14px;margin-top:6px;font-weight:500}',
    '.fhelp{font-size:14px;color:#5b6470;margin-top:6px}',
    '.row2{display:grid;grid-template-columns:1fr;gap:0 12px}',
    '@media (min-width:480px){.row2{grid-template-columns:1fr 1fr}}',
    '.rowzip{display:grid;grid-template-columns:minmax(0,6.5em) minmax(0,1fr);gap:0 10px}',
    '.addr{margin-top:20px}',
    '.addr .fld{margin-top:8px}',
    '.chk{display:flex;gap:12px;align-items:flex-start;margin-top:20px;padding:12px 14px;border:1.5px solid #d6dae0;border-radius:12px;cursor:pointer;font-size:14px;line-height:1.5;color:#2b323a}',
    '.chk.bad{border-color:#b42318}',
    '.chk input{flex:none;width:22px;height:22px;margin:1px 0 0;accent-color:var(--acc);cursor:pointer}',
    '.hp{position:absolute!important;left:-10000px!important;top:auto!important;width:1px!important;height:1px!important;overflow:hidden!important}',
    /* buttons */
    '.nav{display:flex;flex-wrap:wrap;gap:10px;margin-top:22px;align-items:center}',
    '.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:52px;padding:12px 20px;border-radius:12px;',
    'border:1.5px solid transparent;font-size:16px;font-weight:650;line-height:1.2;text-decoration:none;transition:filter .15s,background-color .15s}',
    '.btn svg{width:20px;height:20px;flex:none;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}',
    '.pri{background:var(--acc);color:var(--acc-on);flex:1 1 100%}',
    '.pri:hover{filter:brightness(.93)}',
    '.pri:disabled{opacity:.7;filter:none}',
    '.sec{background:#fff;color:#1b2128;border-color:#c5cbd3;flex:1 1 100%}',
    '.sec:hover{background:#f4f5f7}',
    '@media (min-width:480px){.nav{flex-direction:row-reverse;justify-content:flex-start}.pri{flex:0 1 auto;min-width:210px}.sec{flex:0 0 auto}}',
    '.link{display:inline-flex;align-items:center;background:none;border:0;padding:8px 2px;color:var(--acc-ink);font-size:15px;font-weight:600;text-decoration:underline;text-underline-offset:3px;min-height:44px;text-align:left}',
    '.skip{margin-top:10px}',
    /* search */
    '.srch{margin-top:14px}',
    '.srch .in{align-items:center}',
    '.srch svg{width:20px;height:20px;margin-left:12px;flex:none;fill:none;stroke:#7a838e;stroke-width:2;stroke-linecap:round}',
    '.srch input::-webkit-search-cancel-button{-webkit-appearance:searchfield-cancel-button}',
    '.empty{margin-top:14px;font-size:15px;color:#4a535e}',
    /* result */
    '.res{margin-top:14px;border-radius:16px;background:var(--acc-soft);border:1px solid var(--acc-line);padding:18px 16px;text-align:center}',
    '.res .job{font-size:14px;color:#4a535e}',
    '.price{display:block;font-size:30px;line-height:1.2;font-weight:750;color:#14181d;margin-top:4px;font-variant-numeric:tabular-nums;letter-spacing:-.01em}',
    '@media (min-width:480px){.price{font-size:36px}}',
    '.price.visit{font-size:24px}',
    '.vat{font-size:14px;color:#4a535e;margin-top:2px}',
    '.res .rough{display:inline-block;font-size:12.5px;font-weight:650;letter-spacing:.02em;text-transform:uppercase;color:var(--acc-ink);margin-top:6px}',
    '.res .rv{font-size:15px;font-weight:600;color:#14181d;margin-top:10px}',
    '.res .ic{width:40px;height:40px;margin:2px auto 6px;fill:none;stroke:var(--acc-ink);stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}',
    '.res .vb{font-size:15px;color:#3b434c;margin-top:8px;text-align:left}',
    '.inc{margin-top:18px}',
    '.inc-h{font-size:15px;font-weight:650;color:#1b2128}',
    '.inc ul{margin-top:8px;display:grid;gap:6px}',
    '.inc li{display:flex;gap:10px;align-items:flex-start;font-size:15px;color:#2b323a}',
    '.inc li svg{width:18px;height:18px;flex:none;margin-top:2px;fill:none;stroke:var(--acc-ink);stroke-width:2.5;stroke-linecap:round;stroke-linejoin:round}',
    '.note{display:flex;gap:10px;align-items:flex-start;margin-top:16px;padding:12px 14px;border-radius:12px;background:#f5f6f8;font-size:14px;color:#3b434c}',
    '.note svg{width:20px;height:20px;flex:none;fill:none;stroke:#5b6470;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}',
    '.note p+p{margin-top:4px}',
    /* states */
    '.load{display:flex;align-items:center;gap:12px;padding:28px 4px;color:#4a535e;font-size:16px}',
    '.spin{width:22px;height:22px;border-radius:50%;border:3px solid #e1e4e8;border-top-color:var(--acc);animation:sm-spin .8s linear infinite;flex:none}',
    '.btn .spin{width:18px;height:18px;border-color:rgba(255,255,255,.35);border-top-color:currentColor}',
    '@keyframes sm-spin{to{transform:rotate(360deg)}}',
    '.alert{margin-top:14px;padding:14px 16px;border-radius:12px;background:#fef3f2;border:1px solid #fecdca;color:#7a271a;font-size:15px}',
    '.alert b{display:block;margin-bottom:2px}',
    '.alert.soft{background:#f5f6f8;border-color:#e1e4e8;color:#2b323a}',
    '.contact{margin-top:14px;padding:12px 14px;border-radius:12px;border:1px solid #e1e4e8;font-size:15px}',
    '.contact p{color:#4a535e}',
    '.contact ul{margin-top:4px;display:grid;gap:2px}',
    '.contact li{display:flex;gap:6px;flex-wrap:wrap;align-items:baseline}',
    '.contact a{font-weight:600;display:inline-block;padding:4px 0;min-height:32px}',
    '.ok{display:flex;align-items:center;justify-content:center;width:56px;height:56px;border-radius:50%;background:var(--acc);margin-bottom:14px}',
    '.ok svg{width:30px;height:30px;fill:none;stroke:var(--acc-on);stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round}',
    '.sum{margin-top:16px;padding:12px 14px;border-radius:12px;background:#f5f6f8;font-size:15px;color:#1b2128}',
    '.sum b{display:block;font-size:13px;color:#5b6470;font-weight:600}',
    '.ref{font-size:20px;font-weight:700;letter-spacing:.01em}',
    '.photos{margin-top:16px}',
    '.photos ul{margin-top:6px;display:grid;gap:4px}',
    '.photos li{font-size:15px;color:#2b323a;padding-left:18px;position:relative}',
    '.photos li::before{content:"";position:absolute;left:4px;top:.65em;width:6px;height:6px;border-radius:50%;background:#8a929c}',
    '.ts{margin-top:16px}',
    '.ft{margin-top:18px;padding-top:10px;border-top:1px solid #eef0f3;font-size:12px;color:#7a838e;text-align:center}',
    '.sr{position:absolute!important;width:1px!important;height:1px!important;padding:0!important;margin:-1px!important;overflow:hidden!important;clip:rect(0,0,0,0)!important;white-space:nowrap!important;border:0!important}',
    '@media (prefers-reduced-motion:reduce){.w *,.w *::before,.w *::after{transition:none!important;scroll-behavior:auto!important}.spin{animation-duration:2.4s!important}}'
  ].join('\n');

  var reduceMotion = function () {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  };

  /* ------------------------------------------------------------- the widget */

  function Widget(host) {
    this.host = host;
    this.key = (host.getAttribute('data-sm-rechner') || '').trim();
    var lang = (host.getAttribute('data-lang') || '').toLowerCase().slice(0, 2);
    this.lang = lang === 'en' ? 'en' : 'de';
    this.t = TEXT[this.lang];
    var api = (host.getAttribute('data-api') || '').trim();
    this.api = (api || SCRIPT_ORIGIN).replace(/\/+$/, '');
    var cached = cacheGet(this.key);
    this.state = {
      // The mode from the last /config answer on this browser, or null: until
      // it is known the widget speaks neither of prices nor of a contact form.
      mode: validMode(cached && cached.mode),
      // One id per form ("both" has two): a resend after a lost answer
      // returns the same lead, a different enquiry never reuses it.
      submissionIds: {},
      step: 'loading', config: null, jobs: [], job: null, questions: [], photos: [], qi: 0,
      answers: {}, estimate: null, estimateError: null, contact: {}, errors: {}, sending: false,
      fatal: null, search: '', submitted: null, draft: null, qerrorText: null
    };
    this.interacted = false;
    this.seq = 0;
    if (!host.attachShadow) {
      // A browser without Shadow DOM gets one plain sentence, not unstyled controls.
      host.textContent = this.unavailText();
      return;
    }
    this.root = host.attachShadow({ mode: 'open' });
    this.wrap = el('div', { class: 'w', lang: this.lang });
    this.root.appendChild(el('style', { text: STYLE }));
    this.root.appendChild(this.wrap);
    this.applyAccent(cached && cached.accent);
    this.render();
    this.loadConfig();
  }

  Widget.prototype.applyAccent = function (hex) {
    this.wrap.setAttribute('style', accentVars(hex));
  };

  Widget.prototype.business = function () {
    var cfg = this.state.config;
    if (cfg && cfg.business) return cfg.business;
    var c = cacheGet(this.key);
    if (c && c.business && c.business.name) return c.business;
    // Last resort: the contact the Betrieb put into the snippet itself, so a
    // visitor is never left without a way to reach the Betrieb.
    var h = this.host;
    var snip = {
      name: (h.getAttribute('data-name') || '').trim() || null,
      phone: (h.getAttribute('data-tel') || '').trim() || null,
      email: (h.getAttribute('data-mail') || '').trim() || null
    };
    return (snip.name || snip.phone || snip.email) ? snip : {};
  };

  Widget.prototype.bizName = function () {
    return this.business().name || (this.lang === 'en' ? 'the business' : 'der Betrieb');
  };

  /* ---- network: CORS simple requests only ---- */

  /* The page origin, for the read-only GETs: the server lets a shared
     cache (CDN) keep an answer only for a URL that names the origin it was
     allowed for (its answer carries Access-Control-Allow-Origin for that
     one origin). Null in a sandboxed frame, which is refused anyway. */
  function pageOrigin() {
    try {
      var o = window.location.origin;
      return o && o !== 'null' ? o : null;
    } catch (e) { return null; }
  }

  Widget.prototype.url = function (path, withLang) {
    var u = this.api + '/api/site-open/' + encodeURIComponent(this.key) + path;
    if (withLang) {
      u += (u.indexOf('?') >= 0 ? '&' : '?') + 'lang=' + this.lang;
      var o = pageOrigin();
      if (o) u += '&o=' + encodeURIComponent(o);
    }
    return u;
  };

  Widget.prototype.request = function (method, path, body) {
    var self = this;
    /* /config and /jobs may come from the browser cache for up to a minute
       (the server's Cache-Control, with an ETag to revalidate); what a
       visitor sends never does. */
    var opts = { method: method, mode: 'cors', credentials: 'omit',
                 cache: method === 'GET' ? 'default' : 'no-store' };
    if (body !== undefined) {
      opts.headers = { 'Content-Type': 'text/plain;charset=UTF-8' };
      opts.body = JSON.stringify(body);
    }
    var url = this.url(path, method === 'GET');
    return fetch(url, opts).then(function (res) {
      return res.text().then(function (txt) {
        var data = null;
        try { data = txt ? JSON.parse(txt) : null; } catch (e) { data = null; }
        if (!res.ok) {
          var err = new Error('HTTP ' + res.status);
          err.status = res.status;
          err.data = data;
          var ra = res.headers.get('Retry-After');
          err.retryAfter = (data && Number(data.retry_after)) || (ra && isFinite(Number(ra)) ? Number(ra) : null);
          if (res.status === 403) self.warnOrigin();
          throw err;
        }
        return data;
      });
    }, function () {
      /* A CORS refusal, a server error without CORS headers and a dropped
         connection all look alike from here. Two probes tell them apart:
         /config readable → the server is fine with this origin (so it was a
         server error); /config unreadable but answered in no-cors mode → the
         origin is not allowed; no answer at all → the connection. */
      var err = new Error('network');
      err.status = 0;
      var cfgUrl = self.url('/config', true);
      var plain = { method: 'GET', credentials: 'omit', cache: 'no-store' };
      return fetch(cfgUrl, Object.assign({ mode: 'cors' }, plain)).then(function (res) {
        err.status = res.status === 403 || res.status === 404 ? res.status : 502;
        if (res.status === 403) self.warnOrigin();
        throw err;
      }, function () {
        return fetch(cfgUrl, Object.assign({ mode: 'no-cors' }, plain)).then(function () {
          err.status = -1; // answered, but not readable here: origin not allowed
          self.warnOrigin();
          throw err;
        }, function () { throw err; });
      });
    });
  };

  /* Where the widget runs, for the console warning. A site builder may put
     custom HTML into a frame: on its own content host (a real origin, which
     the Betrieb can add under Websites) or sandboxed (origin "null", which
     can never be allowed: the server answers 403 origin_opaque). */
  function frameKind() {
    var opaque = false;
    try { opaque = window.location.origin === 'null' || window.origin === 'null'; } catch (e) { opaque = true; }
    if (opaque) return 'opaque';
    var framed = false;
    try { framed = window.top !== window.self; } catch (e) { framed = true; }
    return framed ? 'frame' : 'page';
  }

  Widget.prototype.warnOrigin = function () {
    if (this.warned) return;
    this.warned = true;
    var kind = frameKind();
    if (kind === 'opaque') {
      if (window.console && console.warn) {
        console.warn('[ServiceMarket Anfragen-Rechner] Der Rechner läuft hier in einem abgeschotteten Rahmen ' +
          '(Origin "null", z. B. ein isolierter HTML-Block eines Baukastens) und kann so nicht antworten. ' +
          'Fügen Sie das Code-Schnipsel direkt in die Seite oder in den Kopf-/Fußbereich der Website ein. / ' +
          'The calculator runs in a sandboxed frame (origin "null") and cannot answer there: paste the snippet ' +
          'into the page itself or the site-wide header/footer code.');
      }
      return;
    }
    // As the settings page wants it: without www, with the port if there is
    // one (localhost:8080, 192.168.0.5:3000).
    var host = window.location.hostname.replace(/^www\./, '') + (window.location.port ? ':' + window.location.port : '');
    if (window.console && console.warn) {
      console.warn('[ServiceMarket Anfragen-Rechner] Der Rechner "' + this.key + '" antwortet dieser Website (' +
        window.location.origin + ') nicht. Meist fehlt die Domain: in ServiceMarket unter Einstellungen → Anfragen-Rechner → ' +
        'Websites "' + host + '" hinzufügen. Prüfen Sie auch, ob der Rechner eingeschaltet ist und der Schlüssel im ' +
        'Code-Schnipsel noch stimmt (nach "Neuen Schlüssel erzeugen" gilt nur noch der neue). / The calculator does not ' +
        'answer this website: add the domain "' + host + '" under Settings → Anfragen-Rechner → Websites, and check that ' +
        'the calculator is switched on and the key in the snippet is current.' +
        (kind === 'frame' ? ' Hinweis / Note: der Rechner läuft in einem Rahmen (iframe) mit der Adresse "' + host +
          '" – das ist die Adresse, die eingetragen werden muss, oder Sie fügen das Schnipsel direkt in die Seite ein. / ' +
          'The widget runs inside a frame at "' + host + '": add that address, or paste the snippet into the page itself.' : ''));
    }
  };

  Widget.prototype.waitText = function (e) {
    var t = this.t;
    var s = e && e.retryAfter;
    if (!s || !isFinite(s) || s <= 0) return t.wait_few;
    if (s <= 90) return t.wait_one;
    if (s < 3300) return fmt(t.wait_min, { n: Math.ceil(s / 60) });
    if (s <= 5400) return t.wait_hour;
    return fmt(t.wait_hours, { n: Math.ceil(s / 3600) });
  };

  /* Unknown, disabled or rotated key (404), origin not allowed (403 / an
     unreadable answer) and "no jobs" all read the same to a visitor: not
     available, here is how to reach the Betrieb. */
  Widget.prototype.isUnavailable = function (e) {
    return !!e && (e.status === 403 || e.status === 404 || e.status === -1 || e.status === 401);
  };

  /* "Not available" in the words of what the Betrieb chose to show. */
  Widget.prototype.unavailText = function () {
    var t = this.t;
    var m = this.state.mode;
    if (m === 'contact') return t.err_form_unavailable;
    if (m === 'calculator') return t.err_unavailable;
    return t.err_unavailable_any;
  };

  Widget.prototype.errorText = function (e) {
    var t = this.t;
    if (!e) return t.err_server;
    if (this.isUnavailable(e)) return this.unavailText();
    if (e.status === 429) return fmt(t.err_rate, { wait: this.waitText(e) });
    if (e.status === 0) return t.err_network;
    return t.err_server;
  };

  Widget.prototype.serverDetail = function (e) {
    var d = e && e.data && (e.data.detail || e.data.message || e.data.error);
    if (typeof d === 'string' && d.length < 240) return d;
    if (Array.isArray(d) && d.length && d[0] && typeof d[0].msg === 'string') return d[0].msg;
    return '';
  };

  Widget.prototype.loadConfig = function () {
    var self = this;
    var s = this.state;
    s.step = 'loading';
    s.fatal = null;
    this.render();
    if (!this.key) { s.fatal = { text: this.unavailText() }; s.step = 'fatal'; this.render(); return; }
    var my = ++this.seq;
    this.request('GET', '/config').then(function (cfg) {
      if (my !== self.seq) return;
      cfg = cfg || {};
      s.config = cfg;
      s.jobs = (cfg.jobs || []).filter(function (j) { return j && j.key; });
      s.mode = validMode(cfg.mode) || 'calculator';
      s.formOnly = false;
      self.applyAccent(cfg.accent);
      // Remembered so that a later "not available" can still say how to reach the Betrieb.
      // The mode too, so that the next first paint already uses the right words.
      cacheSet(self.key, { business: cfg.business || {}, accent: cfg.accent || null, mode: s.mode });
      if (cfg.contact_form && (s.mode === 'contact' || !s.jobs.length)) {
        // The plain contact form: contact-only, or "both" with no Leistung on offer.
        s.single = false;
        s.formOnly = true;
        s.step = 'cform';
        self.render();
        if (self.interacted) self.focusHeading();
      } else if (cfg.available === false || !s.jobs.length) {
        s.fatal = { text: self.unavailText(), hint: self.t.err_unavailable_hint };
        s.step = 'fatal';
        self.render();
      } else if (s.jobs.length === 1 && !cfg.contact_form) {
        s.single = true; // one Leistung only: nothing to choose
        self.pickJob(s.jobs[0], true);
      } else {
        s.single = false;
        s.step = 'pick';
        self.render();
        if (self.interacted) self.focusHeading();
      }
    }, function (e) {
      if (my !== self.seq) return;
      var unavailable = self.isUnavailable(e);
      s.fatal = {
        text: self.errorText(e),
        hint: unavailable ? self.t.err_unavailable_hint : null,
        retry: !unavailable || e.status === -1
      };
      s.step = 'fatal';
      self.render();
    });
  };

  Widget.prototype.pickJob = function (job, auto) {
    var self = this;
    var s = this.state;
    if (!s.job || s.job.key !== job.key) {
      s.answers = {}; s.estimate = null; s.estimateError = null; s.questions = []; s.photos = [];
    }
    s.job = job;
    s.qi = 0;
    s.draft = null;
    s.qerrorText = null;
    s.step = 'qload';
    s.qerror = null;
    if (!auto) this.interacted = true;
    this.render();
    var my = ++this.seq;
    this.request('GET', '/jobs/' + encodeURIComponent(job.key)).then(function (data) {
      if (my !== self.seq) return;
      s.questions = normQuestions(data);
      s.photos = ((data && (data.photo_hints || data.photo_requests)) || []).map(function (p) {
        return typeof p === 'string' ? p : (p && (p.label || p.label_de)) || '';
      }).filter(Boolean);
      if (!job.label && data && (data.label || data.label_de)) job.label = data.label || data.label_de;
      if (!s.questions.length) { self.fetchEstimate(); return; }
      s.step = 'ask';
      self.render();
      self.focusHeading();
    }, function (e) {
      if (my !== self.seq) return;
      s.qerror = e;
      s.step = 'qerror';
      self.render();
      self.focusHeading();
    });
  };

  Widget.prototype.fetchEstimate = function () {
    var self = this;
    var s = this.state;
    var t = this.t;
    s.step = 'calc';
    s.estimate = null;
    s.estimateError = null;
    this.render();
    var my = ++this.seq;
    this.request('POST', '/estimate', { job_key: s.job.key, answers: s.answers, website: '' }).then(function (r) {
      if (my !== self.seq) return;
      s.estimate = r || {};
      s.step = 'result';
      self.render();
      self.focusHeading();
    }, function (e) {
      if (my !== self.seq) return;
      var code = e.data && e.data.code;
      var field = e.data && e.data.field;
      var qi = -1;
      s.questions.forEach(function (q, i) { if (q.key === field) qi = i; });
      if (e.status === 422 && qi >= 0 && (code === 'invalid_answers' || code === 'missing_answers')) {
        // One answer was not usable: back to that question, with the reason.
        s.qi = qi;
        s.qerrorText = self.serverDetail(e) || t.need_answer;
        s.draft = null;
        s.step = 'ask';
      } else if (e.status === 404) {
        s.qerror = e;
        s.step = 'qerror';
      } else {
        s.estimateError = e;
        s.step = 'result';
      }
      self.render();
      self.focusHeading();
    });
  };

  /* The estimator could not put a number on these answers (site visit
     needed, out of range, missing data): a 422 from /estimate, or an answer
     without a usable range, or one that says so. */
  /* A range for a job the catalogue prices only after a site visit (a
     façade, a roof): shown, but as a rough guide, never as "the" price. */
  Widget.prototype.isRough = function () {
    var est = this.state.estimate;
    return !!(est && est.site_visit_required) && !this.needsVisit();
  };

  Widget.prototype.estimateLabel = function () {
    return this.isRough() ? this.t.rough_label : this.t.your_estimate;
  };

  Widget.prototype.needsVisit = function () {
    var s = this.state;
    var e = s.estimateError;
    if (e && (e.status === 422 || e.status === 400)) return true;
    var est = s.estimate;
    if (!est) return false;
    if (est.price_available === false || est.priced === false || est.price_on_visit) return true;
    var lo = Number(est.low_gross);
    var hi = Number(est.high_gross);
    return !(isFinite(lo) && lo > 0) && !(isFinite(hi) && hi > 0);
  };

  /* ---- rendering ---- */

  Widget.prototype.stepIndex = function () {
    switch (this.state.step) {
      case 'pick': return 1;
      case 'qload': case 'ask': case 'qerror': return 2;
      case 'calc': case 'result': return 3;
      case 'contact': return 4;
      default: return 0;
    }
  };

  /* The plain contact form is on screen (or was just sent), or the widget
     is contact-only: the header and footer then speak of a form, not of a
     price calculator. */
  Widget.prototype.isContactFlow = function () {
    var s = this.state;
    return s.step === 'cform' || s.mode === 'contact'
      || (s.step === 'done' && !!(s.submitted && s.submitted.kind === 'contact'));
  };

  Widget.prototype.render = function () {
    if (!this.root) return;
    var s = this.state;
    var t = this.t;
    var cfg = s.config || {};
    var w = this.wrap;
    var ae = this.root.activeElement;
    var prevFocusKey = ae && ae.getAttribute ? ae.getAttribute('data-fk') : null;
    var caret = null;
    try { caret = ae && typeof ae.selectionStart === 'number' ? ae.selectionStart : null; } catch (e) { caret = null; }
    while (w.firstChild) w.removeChild(w.firstChild);

    var biz = this.business().name || '';
    var fatal = s.step === 'fatal';
    var plain = this.isContactFlow();
    // Mode unknown (first visit, /config not answered or refused): neutral words only.
    var known = !!s.mode;
    var calc = known && !plain;
    var loading = s.step === 'loading';
    w.appendChild(el('div', { class: 'hd' }, [
      biz && !fatal ? el('p', { class: 'biz', text: biz }) : null,
      fatal ? el('h2', { class: 'hl', text: biz || (plain ? t.c_form : (s.mode === 'calculator' ? t.calculator : t.n_form)) })
        : (loading && !known) ? null
        : el('h2', { class: 'hl', text: cfg.headline || (plain ? t.c_headline : t.default_headline) }),
      (s.step === 'pick' || (loading && calc)) ? el('p', { class: 'sub', text: t.default_sub }) : null
    ]));

    var idx = this.stepIndex();
    if (idx) w.appendChild(this.renderSteps(idx));

    var body;
    switch (s.step) {
      case 'fatal': body = this.renderFatal(); break;
      case 'pick': body = this.renderPick(); break;
      case 'qerror': body = this.renderQError(); break;
      case 'ask': body = this.renderQuestion(); break;
      case 'calc': body = this.renderLoading(t.calculating); break;
      case 'result': body = this.renderResult(); break;
      case 'contact': body = this.renderContact(); break;
      case 'cform': body = this.renderContactForm(); break;
      case 'done': body = this.renderDone(); break;
      default: body = this.renderLoading(t.loading);
    }
    w.appendChild(body);
    w.appendChild(el('p', { class: 'ft', text: plain ? t.c_powered : (calc ? t.powered : t.n_powered) }));

    // Keep focus on the same control across a re-render (typing, ticking).
    if (prevFocusKey) {
      var again = this.root.querySelector('[data-fk="' + prevFocusKey + '"]');
      if (again) {
        again.focus({ preventScroll: true });
        if (caret != null && again.setSelectionRange && /^(text|search|tel|textarea)$/.test(again.type)) {
          try { again.setSelectionRange(caret, caret); } catch (e) { /* ignore */ }
        }
      }
    }
  };

  /* After a step change the visitor caused: focus the new heading (a screen
     reader announces it, Tab starts there) and bring the widget's top back
     into view when the page has scrolled past it. Never on first load: the
     widget must not steal focus or scroll the host page by itself. */
  Widget.prototype.focusHeading = function () {
    if (!this.interacted || !this.root) return;
    var top = this.wrap.getBoundingClientRect().top;
    if (top < 0) {
      try { this.wrap.scrollIntoView({ block: 'start', behavior: reduceMotion() ? 'auto' : 'smooth' }); } catch (e) { this.wrap.scrollIntoView(true); }
    }
    var h = this.root.querySelector('[data-focus-heading]');
    if (h) h.focus({ preventScroll: true });
  };

  Widget.prototype.go = function (step) {
    this.interacted = true;
    this.state.step = step;
    this.render();
    this.focusHeading();
  };

  Widget.prototype.renderSteps = function (idx) {
    var t = this.t;
    var bar = el('div', { class: 'bar', 'aria-hidden': 'true' });
    var lab = el('div', { class: 'steps-l', 'aria-hidden': 'true' });
    for (var i = 1; i <= 4; i++) {
      bar.appendChild(el('span', { class: i <= idx ? 'on' : null }));
      lab.appendChild(el('span', { class: i === idx ? 'on' : null, text: t.steps[i - 1] }));
    }
    return el('div', { class: 'steps' }, [
      el('p', { class: 'steps-t' }, [
        el('span', { text: fmt(t.step_of, { n: idx, m: 4 }) }),
        el('b', { text: t.steps[idx - 1] })
      ]),
      bar, lab
    ]);
  };

  Widget.prototype.renderLoading = function (text) {
    return el('div', { class: 'load', role: 'status', 'aria-live': 'polite' }, [
      el('span', { class: 'spin', 'aria-hidden': 'true' }), el('span', { text: text })
    ]);
  };

  Widget.prototype.contactBlock = function (lead) {
    var b = this.business();
    if (!b.phone && !b.email) return null;
    var t = this.t;
    var items = [];
    if (b.phone) {
      items.push(el('li', null, [t.phone_l + ':', el('a', { href: 'tel:' + String(b.phone).replace(/[^\d+]/g, ''), text: b.phone })]));
    }
    if (b.email) {
      items.push(el('li', null, [t.email_l + ':', el('a', { href: 'mailto:' + b.email, text: b.email })]));
    }
    return el('div', { class: 'contact' }, [
      el('p', { text: fmt(lead || t.reach, { biz: b.name || this.bizName() }) }),
      el('ul', null, items)
    ]);
  };

  Widget.prototype.renderFatal = function () {
    var self = this;
    var f = this.state.fatal || {};
    var contact = this.contactBlock();
    return el('div', null, [
      el('div', { class: 'alert soft', role: 'alert' }, [
        el('b', { text: f.text || this.t.err_server }),
        // Without a cached contact the hint would point nowhere; say nothing more then.
        f.hint && contact ? el('span', { text: f.hint }) : null
      ]),
      contact,
      f.retry ? el('div', { class: 'nav' }, [
        el('button', { type: 'button', class: 'btn pri', onclick: function () { self.interacted = true; self.loadConfig(); } }, this.t.retry)
      ]) : null
    ]);
  };

  Widget.prototype.renderQError = function () {
    var self = this;
    var s = this.state;
    var t = this.t;
    var e = s.qerror;
    var gone = e && e.status === 404;
    var blocked = e && (e.status === 403 || e.status === -1);
    var nav = el('div', { class: 'nav' });
    if (!gone && !blocked) {
      nav.appendChild(el('button', { type: 'button', class: 'btn pri', onclick: function () { self.pickJob(s.job); } }, t.retry));
    }
    if (gone && !s.single) {
      // The Leistung was switched off since the list loaded: fetch the list again.
      nav.appendChild(el('button', { type: 'button', class: 'btn pri', onclick: function () { self.interacted = true; s.job = null; self.loadConfig(); } }, [t.other_job, svg(ICON_CHEVRON)]));
    } else if (!s.single && !blocked) {
      nav.appendChild(el('button', { type: 'button', class: 'btn sec', onclick: function () { self.go('pick'); } }, [svg(ICON_BACK), t.back]));
    }
    return el('div', null, [
      el('h3', { class: 'sr', tabindex: '-1', 'data-focus-heading': '', text: (s.job && s.job.label) || '' }),
      el('div', { class: 'alert' + (gone || blocked ? ' soft' : ''), role: 'alert' }, [
        el('b', { text: gone ? t.err_job_gone : this.errorText(e) })
      ]),
      this.contactBlock(),
      nav.childNodes.length ? nav : null
    ]);
  };

  Widget.prototype.renderPick = function () {
    var self = this;
    var s = this.state;
    var t = this.t;
    var jobs = s.jobs;
    var q = s.search.trim().toLowerCase();
    var shown = q ? jobs.filter(function (j) {
      return (String(j.label || j.key) + ' ' + (j.group || '')).toLowerCase().indexOf(q) >= 0;
    }) : jobs;

    var groups = {};
    var order = [];
    shown.forEach(function (j) {
      var g = j.group || '';
      if (!groups[g]) { groups[g] = []; order.push(g); }
      groups[g].push(j);
    });
    var showGroups = order.length > 1;
    var list = el('div', { class: 'list' });
    order.forEach(function (g) {
      if (showGroups && g) list.appendChild(el('p', { class: 'grp', text: g }));
      groups[g].forEach(function (j) {
        list.appendChild(el('button', {
          type: 'button', class: 'opt', 'data-fk': 'job-' + j.key,
          onclick: function () { self.pickJob(j); }
        }, [el('span', { class: 'lbl', text: j.label || j.key }), svg(ICON_CHEVRON, 'chev')]));
      });
    });

    var kids = [
      el('h3', { class: 'h', tabindex: '-1', 'data-focus-heading': '', text: t.pick_title }),
      el('p', { class: 'hint', text: t.pick_hint })
    ];
    if (jobs.length > 7) {
      kids.push(el('div', { class: 'srch' }, el('div', { class: 'in' }, [
        svg(ICON_SEARCH),
        el('input', {
          type: 'search', value: s.search, placeholder: t.search_ph, 'aria-label': t.search,
          autocomplete: 'off', enterkeyhint: 'search', 'data-fk': 'search',
          oninput: function (e) { s.search = e.target.value; self.render(); }
        })
      ])));
    }
    var cfg = s.config || {};
    if (!shown.length) {
      kids.push(el('p', { class: 'empty', role: 'status', text: t.no_match }));
      if (!cfg.contact_form) kids.push(this.contactBlock());
    } else {
      kids.push(list);
    }
    if (cfg.contact_form) {
      // "both": work the list does not name goes as a plain message.
      kids.push(el('button', { type: 'button', class: 'link skip', 'data-fk': 'to-cform',
        onclick: function () { s.errors = {}; self.go('cform'); } }, t.c_other));
    }
    return el('div', null, kids);
  };

  Widget.prototype.unitLabel = function (u) {
    if (!u) return '';
    var map = UNITS[this.lang];
    var k = String(u).toLowerCase();
    return Object.prototype.hasOwnProperty.call(map, k) ? map[k] : String(u);
  };

  Widget.prototype.nextQuestion = function () {
    var s = this.state;
    s.draft = null;
    s.qerrorText = null;
    if (s.qi < s.questions.length - 1) {
      s.qi += 1;
      this.go('ask');
    } else {
      this.interacted = true;
      this.fetchEstimate();
    }
  };

  Widget.prototype.prevQuestion = function () {
    var s = this.state;
    s.draft = null;
    s.qerrorText = null;
    if (s.qi > 0) { s.qi -= 1; this.go('ask'); }
    else if (!s.single) this.go('pick');
  };

  Widget.prototype.renderQuestion = function () {
    var self = this;
    var s = this.state;
    var t = this.t;
    var q = s.questions[s.qi];
    var n = s.qi + 1;
    var m = s.questions.length;
    var has = Object.prototype.hasOwnProperty.call(s.answers, q.key);
    var cur = s.answers[q.key];
    var hid = 'q-h';
    var helpId = 'q-help';
    var errId = 'q-err';

    var kids = [
      el('p', { class: 'ctx' }, [
        el('span', { text: (s.job && s.job.label) || '' }),
        el('span', { text: fmt(t.question_of, { n: n, m: m }) })
      ]),
      el('div', { class: 'qbar', 'aria-hidden': 'true' }, el('i', { style: 'width:' + Math.round(n / m * 100) + '%' })),
      el('h3', { class: 'h', id: hid, tabindex: '-1', 'data-focus-heading': '', text: q.label }),
      q.help ? el('p', { class: 'hint', id: helpId, text: q.help }) : null
    ];

    var choose = function (v) {
      s.answers[q.key] = v;
      s.qerrorText = null;
      self.render();
      // Let the tick show for a moment before the next question comes in.
      setTimeout(function () {
        if (s.step === 'ask' && s.questions[s.qi] === q) self.nextQuestion();
      }, reduceMotion() ? 0 : 220);
    };

    var isYear = /^(jahr|year)$/i.test(q.unit || '') || /baujahr/.test(q.key);
    function submitValue() {
      var v = s.draft && s.draft.key === q.key ? s.draft.value : (has && cur != null ? String(cur) : '');
      if (q.type === 'text') {
        v = String(v || '').trim();
        if (!v && q.required) { s.qerrorText = t.need_answer; self.render(); return; }
        if (v) s.answers[q.key] = v.slice(0, 500); else delete s.answers[q.key];
      } else {
        var num = parseNum(v);
        if (num === null) {
          if (q.required) { s.qerrorText = t.need_answer; self.render(); return; }
          delete s.answers[q.key];
        } else if (isNaN(num) || num < 0 || (isYear && (num < 1000 || num > 2100))) {
          s.qerrorText = isYear ? t.bad_year : t.bad_number; self.render(); return;
        } else if (q.min != null && num < q.min) {
          s.qerrorText = fmt(t.too_small, { min: q.min }); self.render(); return;
        } else if (q.max != null && num > q.max) {
          s.qerrorText = fmt(t.too_big, { max: q.max }); self.render(); return;
        } else {
          s.answers[q.key] = num;
        }
      }
      self.nextQuestion();
    }

    if (q.type === 'bool') {
      kids.push(el('div', { class: 'yn', role: 'group', 'aria-labelledby': hid }, [[true, t.yes], [false, t.no]].map(function (p) {
        var on = has && cur === p[0];
        return el('button', {
          type: 'button', class: 'opt', 'aria-pressed': on ? 'true' : 'false', 'data-fk': 'opt-' + p[0],
          onclick: function () { choose(p[0]); }
        }, [el('span', { class: 'dot' }, svg(ICON_CHECK)), el('span', { text: p[1] })]);
      })));
    } else if (q.type === 'choice') {
      kids.push(el('div', { class: 'list', role: 'group', 'aria-labelledby': hid }, q.options.map(function (o) {
        var on = has && String(cur) === String(o.value);
        return el('button', {
          type: 'button', class: 'opt', 'aria-pressed': on ? 'true' : 'false', 'data-fk': 'opt-' + o.value,
          onclick: function () { choose(o.value); }
        }, [el('span', { class: 'dot' }, svg(ICON_CHECK)), el('span', { class: 'lbl', text: o.label })]);
      })));
    } else if (q.type === 'multi') {
      var sel = Array.isArray(cur) ? cur.slice() : [];
      kids.push(el('div', { class: 'list', role: 'group', 'aria-labelledby': hid }, q.options.map(function (o) {
        var on = sel.indexOf(o.value) >= 0;
        return el('button', {
          type: 'button', class: 'opt', 'aria-pressed': on ? 'true' : 'false', 'data-fk': 'opt-' + o.value,
          onclick: function () {
            var i = sel.indexOf(o.value);
            if (i >= 0) sel.splice(i, 1); else sel.push(o.value);
            s.answers[q.key] = sel.slice();
            self.render();
          }
        }, [el('span', { class: 'dot sq' }, svg(ICON_CHECK)), el('span', { class: 'lbl', text: o.label })]);
      })));
    } else {
      var unit = isYear ? '' : this.unitLabel(q.unit);
      var raw = s.draft && s.draft.key === q.key ? s.draft.value
        : (has && cur != null ? (this.lang === 'de' ? String(cur).replace('.', ',') : String(cur)) : '');
      var desc = [q.help ? helpId : null, s.qerrorText ? errId : null].filter(Boolean).join(' ') || null;
      var input = el('input', {
        type: 'text', id: 'q-in', value: raw, 'aria-labelledby': hid, 'aria-describedby': desc,
        'aria-invalid': s.qerrorText ? 'true' : null, 'data-fk': 'q-in', autocomplete: 'off', enterkeyhint: 'next',
        inputmode: q.type === 'text' ? null : (isYear ? 'numeric' : 'decimal'),
        placeholder: q.placeholder || (q.type === 'text' ? null
          : (q.dflt != null && !isYear ? fmt(t.example_ph, { v: this.lang === 'de' ? String(q.dflt).replace('.', ',') : q.dflt }) : (isYear ? t.year_ph : t.number_ph))),
        oninput: function (e) { s.draft = { key: q.key, value: e.target.value }; }
      });
      input.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') { e.preventDefault(); submitValue(); }
      });
      kids.push(el('div', { class: 'fld' + (q.type === 'text' ? '' : ' big') }, [
        el('div', { class: 'in' + (s.qerrorText ? ' bad' : '') }, [
          input,
          unit ? el('span', { class: 'u', text: unit }) : null
        ]),
        s.qerrorText ? el('p', { class: 'err', id: errId, role: 'alert', text: s.qerrorText }) : null
      ]));
    }
    if (q.type === 'multi' && s.qerrorText) kids.push(el('p', { class: 'err', role: 'alert', text: s.qerrorText }));

    var nav = el('div', { class: 'nav' });
    var typed = q.type === 'number' || q.type === 'text';
    if (typed || q.type === 'multi' || has) {
      nav.appendChild(el('button', {
        type: 'button', class: 'btn pri', 'data-fk': 'next',
        onclick: function () {
          if (typed) submitValue();
          else if (q.type === 'multi' && q.required && !(s.answers[q.key] || []).length) { s.qerrorText = t.need_answer; self.render(); }
          else self.nextQuestion();
        }
      }, [t.next, svg(ICON_CHEVRON)]));
    }
    if (n > 1 || !s.single) {
      nav.appendChild(el('button', { type: 'button', class: 'btn sec', 'data-fk': 'back', onclick: function () { self.prevQuestion(); } }, [svg(ICON_BACK), t.back]));
    }
    if (nav.childNodes.length) kids.push(nav);
    if (!q.required) {
      kids.push(el('button', {
        type: 'button', class: 'link skip', 'data-fk': 'skip',
        onclick: function () { delete s.answers[q.key]; self.nextQuestion(); }
      }, t.skip));
    }
    return el('div', null, kids);
  };

  Widget.prototype.money = function () {
    var cfg = this.state.config || {};
    var cur = (this.state.estimate && this.state.estimate.currency) || cfg.currency || 'EUR';
    var loc = this.lang === 'en' ? 'en-GB' : (String(cfg.country || 'AT').toUpperCase() === 'DE' ? 'de-DE' : 'de-AT');
    try {
      return new Intl.NumberFormat(loc, { style: 'currency', currency: cur, maximumFractionDigits: 0, minimumFractionDigits: 0 });
    } catch (e) {
      return { format: function (x) { return Math.round(x) + ' ' + cur; } };
    }
  };

  Widget.prototype.rangeText = function (est) {
    if (!est) return '';
    var nf = this.money();
    var lo = Number(est.low_gross);
    var hi = Number(est.high_gross);
    var okLo = isFinite(lo) && lo > 0;
    var okHi = isFinite(hi) && hi > 0;
    if (!okLo && !okHi) return '';
    if (!okLo || !okHi || lo === hi) return nf.format(okLo ? lo : hi);
    return nf.format(lo) + ' – ' + nf.format(hi);
  };

  Widget.prototype.renderResult = function () {
    var self = this;
    var s = this.state;
    var t = this.t;
    var est = s.estimate;
    var visit = this.needsVisit();
    var rough = this.isRough();
    var kids = [el('h3', { class: 'h', tabindex: '-1', 'data-focus-heading': '', text: visit ? t.visit_title : t.result_title })];

    if (!est && !visit) {
      // The price could not be fetched (network, rate limit, server): the
      // enquiry is still possible, and so is trying again.
      var e = s.estimateError;
      var blocked = this.isUnavailable(e);
      kids.push(el('div', { class: 'alert' + (blocked ? ' soft' : ''), role: 'alert' }, [
        el('b', { text: blocked ? t.err_unavailable : t.err_estimate }),
        blocked ? null : el('span', { text: (e && (e.status === 429 || e.status === 0) ? this.errorText(e) + ' ' : '') + t.err_estimate_hint })
      ]));
      kids.push(this.contactBlock());
      kids.push(el('div', { class: 'nav' }, [
        blocked ? null : el('button', { type: 'button', class: 'btn pri', onclick: function () { self.go('contact'); } }, [t.send_anyway, svg(ICON_CHEVRON)]),
        blocked ? null : el('button', { type: 'button', class: 'btn sec', onclick: function () { self.interacted = true; self.fetchEstimate(); } }, t.retry),
        el('button', { type: 'button', class: 'btn sec', onclick: function () { self.backToQuestions(); } }, [svg(ICON_BACK), t.back])
      ]));
      return el('div', null, kids);
    }

    if (visit) {
      kids.push(el('div', { class: 'res', role: 'status', 'aria-live': 'polite', 'aria-atomic': 'true' }, [
        svg(ICON_VISIT, 'ic'),
        el('p', { class: 'job', text: (s.job && s.job.label) || '' }),
        el('strong', { class: 'price visit', text: t.price_visit }),
        el('p', { class: 'vb', text: fmt(t.visit_body, { biz: this.bizName() }) })
      ]));
    } else {
      kids.push(el('div', { class: 'res', role: 'status', 'aria-live': 'polite', 'aria-atomic': 'true' }, [
        el('p', { class: 'job', text: (s.job && s.job.label) || '' }),
        rough ? el('span', { class: 'rough', 'data-rough': '', text: t.rough_label }) : null,
        el('strong', { class: 'price', text: this.rangeText(est) }),
        el('p', { class: 'vat', text: est.vat_note || t.incl_vat }),
        rough ? el('p', { class: 'rv', text: t.rough_visit }) : null
      ]));
      var inc = (est.includes || []).filter(function (x) { return typeof x === 'string' && x.trim(); });
      if (inc.length) {
        kids.push(el('div', { class: 'inc' }, [
          el('p', { class: 'inc-h', text: t.includes }),
          el('ul', null, inc.map(function (x) { return el('li', null, [svg(ICON_CHECK), el('span', { text: x })]); }))
        ]));
      }
      kids.push(el('div', { class: 'note' }, [
        svg(ICON_INFO),
        el('div', null, [
          el('p', { text: t.disclaimer }),
          est.validity_note && est.validity_note !== t.disclaimer ? el('p', { text: est.validity_note }) : null
        ])
      ]));
    }
    kids.push(el('div', { class: 'nav' }, [
      el('button', { type: 'button', class: 'btn pri', 'data-fk': 'to-contact', onclick: function () { self.go('contact'); } }, [t.send_inquiry, svg(ICON_CHEVRON)]),
      el('button', { type: 'button', class: 'btn sec', onclick: function () { self.backToQuestions(); } }, [svg(ICON_BACK), t.back])
    ]));
    if (!s.single) {
      kids.push(el('button', { type: 'button', class: 'link skip', onclick: function () { self.go('pick'); } }, t.other_job));
    }
    return el('div', null, kids);
  };

  Widget.prototype.backToQuestions = function () {
    var s = this.state;
    if (s.questions.length) { s.qi = s.questions.length - 1; this.go('ask'); }
    else if (!s.single) this.go('pick');
  };

  /* ---- contact step ---- */

  /* Turnstile, when the server asks for it. It can fail to arrive (an ad
     blocker, a strict network, a site key not valid for this domain): then
     the form says so and shows how to reach the Betrieb instead of sending
     an enquiry the server is bound to refuse. */
  var TS_LOAD_TIMEOUT = 15000;

  Widget.prototype.turnstileFailed = function () {
    if (this.tsFailed) return;
    this.tsFailed = true;
    this.state.tsToken = null;
    if (this.state.step === 'contact' || this.state.step === 'cform') this.render();
  };

  Widget.prototype.retryTurnstile = function () {
    var old = document.querySelector('script[data-sm-turnstile]');
    if (old && !window.turnstile && old.parentNode) old.parentNode.removeChild(old);
    if (this.tsRendered && window.turnstile && this.tsWidgetId != null) {
      try { window.turnstile.remove(this.tsWidgetId); } catch (e) { /* ignore */ }
    }
    this.tsRendered = false;
    this.tsWidgetId = null;
    this.tsFailed = false;
    clearTimeout(this.tsTimer);
    this.tsTimer = null;
    this.state.tsToken = null;
    if (this.state.errors) { delete this.state.errors.ts; delete this.state.errors.form; }
    this.render();
  };

  Widget.prototype.ensureTurnstile = function () {
    var self = this;
    var siteKey = (this.state.config || {}).turnstile_site_key;
    if (!siteKey || this.tsRendered || this.tsFailed) return;
    /* Turnstile draws an iframe into a container that lives in the page
       (light DOM) and is shown inside the widget through a <slot>. */
    if (!this.tsBox) {
      this.tsBox = document.createElement('div');
      this.tsBox.setAttribute('slot', 'ts');
      this.host.appendChild(this.tsBox);
    }
    var render = function () {
      if (self.tsRendered || !window.turnstile) return;
      // Arrived after all (a slow network outlasted the timeout): show it again.
      if (self.tsFailed) { self.tsFailed = false; self.render(); }
      try {
        self.tsWidgetId = window.turnstile.render(self.tsBox, {
          sitekey: siteKey,
          language: self.lang,
          callback: function (tok) {
            self.state.tsToken = tok;
            if (self.tsFailed) { self.tsFailed = false; self.render(); }
          },
          'expired-callback': function () { self.state.tsToken = null; },
          // Turnstile could not run (blocked, offline, site key not valid here).
          'error-callback': function () { self.turnstileFailed(); }
        });
        self.tsRendered = true;
      } catch (e) {
        self.turnstileFailed();
      }
    };
    if (window.turnstile) { render(); return; }
    var queue = window.__smTsQueue = window.__smTsQueue || [];
    queue.push(render);
    var failAll = function () {
      (window.__smTsFail || []).splice(0).forEach(function (f) { f(); });
    };
    window.__smTsFail = window.__smTsFail || [];
    window.__smTsFail.push(function () { self.turnstileFailed(); });
    if (!document.querySelector('script[data-sm-turnstile]')) {
      var sc = document.createElement('script');
      sc.src = TURNSTILE_SRC;
      sc.async = true;
      sc.setAttribute('data-sm-turnstile', '');
      sc.onload = function () {
        window.__smTsFail = [];
        (window.__smTsQueue || []).splice(0).forEach(function (f) { f(); });
      };
      sc.onerror = function () {
        if (sc.parentNode) sc.parentNode.removeChild(sc);
        window.__smTsQueue = [];
        failAll();
      };
      (document.head || document.documentElement).appendChild(sc);
    }
    if (!this.tsTimer) {
      this.tsTimer = setTimeout(function () {
        if (!window.turnstile && !self.tsRendered) self.turnstileFailed();
      }, TS_LOAD_TIMEOUT);
    }
  };

  /* One labelled input of an enquiry form (the calculator's contact step
     and the plain contact form), with its error message. */
  Widget.prototype.field = function (name, label, attrs, opts) {
    var self = this;
    var s = this.state;
    var t = this.t;
    var c = s.contact;
    var er = s.errors;
    var lock = s.sending ? true : null;
    opts = opts || {};
    var id = 'c-' + name;
    var errId = id + '-err';
    var desc = [opts.describedBy || null, er[name] ? errId : null].filter(Boolean).join(' ') || null;
    var a = Object.assign({
      id: id, name: name, 'data-fk': id, 'aria-invalid': er[name] ? 'true' : null,
      'aria-describedby': desc, 'aria-required': opts.required ? 'true' : null, readonly: lock,
      oninput: function (e) { c[name] = e.target.value; self.clearError(name); }
    }, attrs || {});
    var control = el(opts.textarea ? 'textarea' : 'input', a);
    control.value = c[name] || '';
    return el('div', { class: 'fld' }, [
      el('label', { for: id }, [label, opts.required ? ' *' : '', opts.optional ? el('span', { class: 'opt-t', text: ' (' + t.optional + ')' }) : null]),
      el('div', { class: 'in' + (er[name] ? ' bad' : '') }, control),
      opts.after || null,
      er[name] ? el('p', { class: 'err', id: errId, text: er[name] }) : null
    ]);
  };

  /* The consent sentence, with the privacy policy linked once. */
  Widget.prototype.consentLabel = function () {
    var t = this.t;
    var cfg = this.state.config || {};
    var consentText = cfg.consent_text || fmt(t.consent_default, { biz: this.bizName() });
    var consentLabel = el('span', null, []);
    var privacyLink = function (label) {
      return el('a', { href: cfg.privacy_url, target: '_blank', rel: 'noopener noreferrer' }, [
        label, el('span', { class: 'sr', text: ' ' + t.opens_new })
      ]);
    };
    // The server's text ends "… in der Datenschutzerklärung." : that word
    // becomes the link, so the policy is named once, not twice.
    var at = cfg.privacy_url ? consentText.toLowerCase().lastIndexOf(PRIVACY_WORD[this.lang] || PRIVACY_WORD.de) : -1;
    if (at >= 0) {
      var wlen = (PRIVACY_WORD[this.lang] || PRIVACY_WORD.de).length;
      consentLabel.appendChild(document.createTextNode(consentText.slice(0, at)));
      consentLabel.appendChild(privacyLink(consentText.slice(at, at + wlen)));
      consentLabel.appendChild(document.createTextNode(consentText.slice(at + wlen)));
    } else {
      consentLabel.appendChild(document.createTextNode(consentText + ' '));
      if (cfg.privacy_url) consentLabel.appendChild(privacyLink(t.privacy));
    }
    return consentLabel;
  };

  Widget.prototype.renderContact = function () {
    var self = this;
    var s = this.state;
    var t = this.t;
    var cfg = s.config || {};
    var c = s.contact;
    var er = s.errors;
    var biz = this.bizName();
    var lock = s.sending ? true : null;

    var field = this.field.bind(this);
    var consentLabel = this.consentLabel();

    var contactErr = er.contact ? 'c-contact-err' : null;
    var form = el('form', {
      novalidate: true, autocomplete: 'on', 'aria-busy': s.sending ? 'true' : null,
      onsubmit: function (e) { e.preventDefault(); self.submit(); }
    }, [
      field('name', t.name, { type: 'text', autocomplete: 'name', enterkeyhint: 'next', maxlength: '120' }, { required: true }),
      el('div', { class: 'row2' }, [
        field('email', t.email, { type: 'email', autocomplete: 'email', inputmode: 'email', enterkeyhint: 'next', spellcheck: 'false', maxlength: '200', autocapitalize: 'off' }, { describedBy: ['c-either', contactErr].filter(Boolean).join(' ') }),
        field('phone', t.phone, { type: 'tel', autocomplete: 'tel', inputmode: 'tel', enterkeyhint: 'next', maxlength: '40' }, { describedBy: ['c-either', contactErr].filter(Boolean).join(' ') })
      ]),
      el('p', { class: 'fhelp', id: 'c-either', text: t.email_or_phone }),
      er.contact ? el('p', { class: 'err', id: 'c-contact-err', text: er.contact }) : null,
      el('fieldset', { class: 'addr' }, [
        el('legend', { class: 'lab', text: t.address }),
        field('street', t.street, { type: 'text', autocomplete: 'street-address', enterkeyhint: 'next', maxlength: '200' }),
        el('div', { class: 'rowzip' }, [
          field('zip', t.zip, { type: 'text', autocomplete: 'postal-code', inputmode: 'numeric', enterkeyhint: 'next', maxlength: '10' }),
          field('city', t.city, { type: 'text', autocomplete: 'address-level2', enterkeyhint: 'next', maxlength: '100' })
        ])
      ]),
      field('message', t.message, { rows: '4', placeholder: t.message_ph, maxlength: '2000' }, { textarea: true, optional: true }),
      // Honeypot: people never see or reach it; form-filling bots fill it.
      el('div', { class: 'hp', 'aria-hidden': 'true' }, [
        el('label', { for: 'c-website', text: 'Website' }),
        el('input', { id: 'c-website', name: 'website', type: 'text', tabindex: '-1', autocomplete: 'off', value: c.website || '', oninput: function (e) { c.website = e.target.value; } })
      ]),
      el('label', { class: 'chk' + (er.consent ? ' bad' : ''), for: 'c-consent' }, [
        el('input', {
          type: 'checkbox', id: 'c-consent', 'data-fk': 'c-consent', checked: !!c.consent, disabled: lock,
          'aria-describedby': er.consent ? 'c-consent-err' : null, 'aria-invalid': er.consent ? 'true' : null,
          'aria-required': 'true', onchange: function (e) { c.consent = e.target.checked; self.clearError('consent'); }
        }),
        consentLabel
      ]),
      er.consent ? el('p', { class: 'err', id: 'c-consent-err', text: er.consent }) : null,
      cfg.turnstile_site_key && !this.tsFailed ? el('div', { class: 'ts' }, el('slot', { name: 'ts' })) : null,
      cfg.turnstile_site_key && this.tsFailed ? this.turnstileFailedBlock() : null,
      er.ts ? el('p', { class: 'err', role: 'alert', text: er.ts }) : null,
      er.form ? el('div', { class: 'alert', role: 'alert', tabindex: '-1', 'data-form-alert': '' }, [el('b', { text: er.form })]) : null,
      er.form && er.showContact && !this.tsFailed ? this.contactBlock() : null,
      el('div', { class: 'nav' }, [
        el('button', { type: 'submit', class: 'btn pri', 'data-fk': 'submit', disabled: lock, 'aria-disabled': lock ? 'true' : null },
          s.sending ? [el('span', { class: 'spin', 'aria-hidden': 'true' }), t.sending] : [t.submit, svg(ICON_CHEVRON)]),
        el('button', { type: 'button', class: 'btn sec', disabled: lock, onclick: function () { s.errors = {}; self.go('result'); } }, [svg(ICON_BACK), t.back])
      ])
    ]);

    var est = s.estimate;
    var summary = el('div', { class: 'sum' }, [
      el('b', { text: (s.job && s.job.label) || '' }),
      el('span', { text: est && !this.needsVisit() ? this.estimateLabel() + ': ' + this.rangeText(est) : t.price_visit })
    ]);

    setTimeout(function () { self.ensureTurnstile(); }, 0);
    return el('div', null, [
      el('h3', { class: 'h', tabindex: '-1', 'data-focus-heading': '', text: t.contact_title }),
      el('p', { class: 'hint', text: fmt(t.contact_hint, { biz: biz }) }),
      summary,
      form
    ]);
  };

  /* The plain contact form (config mode "contact", or "both"): name,
     e-mail and/or phone, the message, an optional postcode, consent. No
     Leistung and no price; it goes to POST /contact. */
  Widget.prototype.renderContactForm = function () {
    var self = this;
    var s = this.state;
    var t = this.t;
    var cfg = s.config || {};
    var c = s.contact;
    var er = s.errors;
    var lock = s.sending ? true : null;
    var field = this.field.bind(this);
    var max = Number(cfg.message_max) > 0 ? Number(cfg.message_max) : 2000;
    var left = max - String(c.message || '').length;
    var contactErr = er.contact ? 'c-contact-err' : null;
    var counter = el('p', { class: 'fhelp', id: 'c-message-left', 'aria-live': 'polite',
      text: left < 200 ? fmt(t.c_message_left, { n: Math.max(left, 0) }) : '' });
    var back = !s.formOnly && s.jobs.length;

    var form = el('form', {
      novalidate: true, autocomplete: 'on', 'aria-busy': s.sending ? 'true' : null,
      onsubmit: function (e) { e.preventDefault(); self.submit(); }
    }, [
      field('name', t.name, { type: 'text', autocomplete: 'name', enterkeyhint: 'next', maxlength: '120' }, { required: true }),
      el('div', { class: 'row2' }, [
        field('email', t.email, { type: 'email', autocomplete: 'email', inputmode: 'email', enterkeyhint: 'next', spellcheck: 'false', maxlength: '200', autocapitalize: 'off' }, { describedBy: ['c-either', contactErr].filter(Boolean).join(' ') }),
        field('phone', t.phone, { type: 'tel', autocomplete: 'tel', inputmode: 'tel', enterkeyhint: 'next', maxlength: '40' }, { describedBy: ['c-either', contactErr].filter(Boolean).join(' ') })
      ]),
      el('p', { class: 'fhelp', id: 'c-either', text: t.email_or_phone }),
      er.contact ? el('p', { class: 'err', id: 'c-contact-err', text: er.contact }) : null,
      el('div', { class: 'rowzip' }, [
        field('zip', t.c_zip, { type: 'text', autocomplete: 'postal-code', inputmode: 'numeric', enterkeyhint: 'next', maxlength: '12' }, { optional: true })
      ]),
      field('message', t.c_message, {
        rows: '5', placeholder: t.c_message_ph, maxlength: String(max),
        oninput: function (e) {
          c.message = e.target.value;
          var n = max - c.message.length;
          counter.textContent = n < 200 ? fmt(t.c_message_left, { n: Math.max(n, 0) }) : '';
          self.clearError('message');
        }
      }, { textarea: true, required: true, describedBy: 'c-message-left', after: counter }),
      // Honeypot: people never see or reach it; form-filling bots fill it.
      el('div', { class: 'hp', 'aria-hidden': 'true' }, [
        el('label', { for: 'c-website', text: 'Website' }),
        el('input', { id: 'c-website', name: 'website', type: 'text', tabindex: '-1', autocomplete: 'off', value: c.website || '', oninput: function (e) { c.website = e.target.value; } })
      ]),
      el('label', { class: 'chk' + (er.consent ? ' bad' : ''), for: 'c-consent' }, [
        el('input', {
          type: 'checkbox', id: 'c-consent', 'data-fk': 'c-consent', checked: !!c.consent, disabled: lock,
          'aria-describedby': er.consent ? 'c-consent-err' : null, 'aria-invalid': er.consent ? 'true' : null,
          'aria-required': 'true', onchange: function (e) { c.consent = e.target.checked; self.clearError('consent'); }
        }),
        this.consentLabel()
      ]),
      er.consent ? el('p', { class: 'err', id: 'c-consent-err', text: er.consent }) : null,
      cfg.turnstile_site_key && !this.tsFailed ? el('div', { class: 'ts' }, el('slot', { name: 'ts' })) : null,
      cfg.turnstile_site_key && this.tsFailed ? this.turnstileFailedBlock() : null,
      er.ts ? el('p', { class: 'err', role: 'alert', text: er.ts }) : null,
      er.form ? el('div', { class: 'alert', role: 'alert', tabindex: '-1', 'data-form-alert': '' }, [el('b', { text: er.form })]) : null,
      er.form && er.showContact && !this.tsFailed ? this.contactBlock() : null,
      el('div', { class: 'nav' }, [
        el('button', { type: 'submit', class: 'btn pri', 'data-fk': 'submit', disabled: lock, 'aria-disabled': lock ? 'true' : null },
          s.sending ? [el('span', { class: 'spin', 'aria-hidden': 'true' }), t.sending] : [t.c_submit, svg(ICON_CHEVRON)]),
        back ? el('button', { type: 'button', class: 'btn sec', disabled: lock, onclick: function () { s.errors = {}; self.go('pick'); } }, [svg(ICON_BACK), t.back]) : null
      ])
    ]);

    setTimeout(function () { self.ensureTurnstile(); }, 0);
    return el('div', null, [
      el('h3', { class: 'h', tabindex: '-1', 'data-focus-heading': '', text: t.contact_title }),
      el('p', { class: 'hint', text: fmt(t.c_sub, { biz: this.bizName() }) }),
      form
    ]);
  };

  /* Turnstile did not arrive: say so, offer to load it again, and show how
     to reach the Betrieb directly. */
  Widget.prototype.turnstileFailedBlock = function () {
    var self = this;
    var t = this.t;
    var contact = this.contactBlock();
    return el('div', { 'data-ts-failed': '' }, [
      el('div', { class: 'alert', role: 'alert', tabindex: '-1', 'data-form-alert': '' }, [
        el('b', { text: t.err_ts_failed }),
        contact ? null : el('span', { text: t.err_ts_failed_hint })
      ]),
      contact,
      el('div', { class: 'nav' }, [
        el('button', { type: 'button', class: 'btn sec', onclick: function () { self.retryTurnstile(); } }, t.ts_retry)
      ])
    ]);
  };

  /* A message goes as soon as the field it is about is touched again, so a
     corrected field never keeps saying it is wrong. */
  Widget.prototype.clearError = function (name) {
    var er = this.state.errors;
    var hit = false;
    if (er[name]) { delete er[name]; hit = true; }
    if ((name === 'email' || name === 'phone') && er.contact) { delete er.contact; hit = true; }
    if (er.form) { delete er.form; hit = true; }
    if (hit) this.render();
  };

  Widget.prototype.validate = function () {
    var t = this.t;
    var c = this.state.contact;
    var er = {};
    var email = String(c.email || '').trim();
    var phone = String(c.phone || '').trim();
    if (String(c.name || '').trim().length < 2) er.name = t.err_name;
    if (!email && !phone) er.contact = t.err_contact;
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) er.email = t.err_email;
    if (phone && (phone.replace(/\D/g, '').length < 6 || !/^[\d\s+\-\/()]+$/.test(phone))) er.phone = t.err_phone;
    if (this.state.step === 'cform') {
      var cfgm = this.state.config || {};
      var max = Number(cfgm.message_max) > 0 ? Number(cfgm.message_max) : 2000;
      var msg = String(c.message || '').trim();
      var zip = String(c.zip || '').trim();
      if (!msg) er.message = t.err_message;
      else if (msg.length > max) er.message = fmt(t.err_message_long, { max: max });
      if (zip && !/^[0-9A-Za-z][0-9A-Za-z \-]{2,11}$/.test(zip)) er.zip = t.err_zip;
    }
    if (!c.consent) er.consent = t.err_consent;
    var cfg = this.state.config || {};
    // Never a blind send: without a token the server refuses the enquiry.
    if (cfg.turnstile_site_key && !this.state.tsToken && !this.tsFailed) {
      er.ts = window.turnstile && this.tsRendered ? t.err_turnstile : t.err_ts_wait;
    }
    if (cfg.turnstile_site_key && this.tsFailed) er.tsFailed = true;
    return er;
  };

  Widget.prototype.submit = function () {
    var self = this;
    var s = this.state;
    var t = this.t;
    if (s.sending) return; // a double click sends once
    this.interacted = true;
    var er = this.validate();
    s.errors = er;
    if (Object.keys(er).length) {
      this.render();
      if (er.tsFailed) {
        var fa = this.root.querySelector('[data-ts-failed] [data-form-alert]');
        if (fa) fa.focus();
        return;
      }
      var first = null;
      ['name', 'email', 'phone', 'zip', 'message', 'consent'].some(function (k) {
        if (er[k]) first = self.root.getElementById('c-' + k);
        return !!first;
      });
      if (!first && er.contact) first = this.root.getElementById('c-email');
      if (first) first.focus();
      return;
    }
    // One id per enquiry, kept across retries: a resend after a lost answer
    // returns the same lead instead of creating a second one.
    var plain = s.step === 'cform';
    var kind = plain ? 'contact' : 'inquiry';
    if (!s.submissionIds[kind]) s.submissionIds[kind] = uuid();
    var sid = s.submissionIds[kind];
    var c = s.contact;
    var trim = function (v) { v = String(v || '').trim(); return v || undefined; };
    var body = plain ? {
      submission_id: sid,
      name: trim(c.name),
      email: trim(c.email),
      phone: trim(c.phone),
      zip: trim(c.zip),
      message: trim(c.message),
      consent: true,
      consent_version: (s.config && s.config.consent_version) || undefined,
      turnstile_token: s.tsToken || undefined,
      website: c.website || ''
    } : {
      submission_id: sid,
      job_key: s.job.key,
      answers: s.answers,
      estimate_ref: (s.estimate && s.estimate.estimate_ref) || undefined,
      name: trim(c.name),
      email: trim(c.email),
      phone: trim(c.phone),
      street: trim(c.street),
      zip: trim(c.zip),
      city: trim(c.city),
      message: trim(c.message),
      consent: true,
      consent_version: (s.config && s.config.consent_version) || undefined,
      turnstile_token: s.tsToken || undefined,
      website: c.website || ''
    };
    s.sending = true;
    this.render();
    this.request('POST', plain ? '/contact' : '/inquiry', body).then(function (r) {
      s.sending = false;
      s.submitted = plain ? {
        kind: 'contact',
        name: body.name,
        reference: (r && (r.reference || r.ref)) || null
      } : {
        name: body.name,
        reference: (r && (r.reference || r.ref)) || null,
        range: s.estimate && !self.needsVisit() ? self.rangeText(s.estimate) : null,
        rangeLabel: self.estimateLabel()
      };
      self.resetTurnstile();
      self.go('done');
    }, function (e) {
      s.sending = false;
      var code = (e.data && e.data.code) || '';
      var field = (e.data && e.data.field) || '';
      var form = e.status === 422 || e.status === 400;
      var detail = form ? self.serverDetail(e) : '';
      s.errors = { form: form ? (detail || t.err_fix) : self.errorText(e), showContact: !form };
      // The server refused the security check: try again, or reach the Betrieb.
      if (code === 'captcha_failed' || /turnstile|captcha|robot/i.test(detail)) s.errors = { form: t.err_captcha, showContact: true };
      if (code === 'consent_required') { s.errors = { consent: t.err_consent }; }
      else if ((code === 'contact_required' || code === 'invalid_contact' || code === 'invalid_body'
                || code === 'message_required') && field) {
        // The server named the field: the message goes next to it.
        var map = { name: 'name', contact: 'contact', email: 'email', phone: 'phone', street: 'street', zip: 'zip', city: 'city', message: 'message' };
        if (map[field]) { s.errors = {}; s.errors[map[field]] = detail || t.err_fix; }
      }
      if (e.status === 404) s.errors = { form: plain ? t.err_form_unavailable : t.err_job_gone, showContact: true };
      self.resetTurnstile();
      self.render();
      var a = self.root.querySelector('[data-form-alert]') || self.root.querySelector('[aria-invalid="true"]');
      if (a) a.focus();
    });
  };

  Widget.prototype.resetTurnstile = function () {
    if (this.tsRendered && window.turnstile && this.tsWidgetId != null) {
      try { window.turnstile.reset(this.tsWidgetId); } catch (e) { /* ignore */ }
    }
    this.state.tsToken = null;
  };

  Widget.prototype.renderDone = function () {
    var self = this;
    var s = this.state;
    var t = this.t;
    var sub = s.submitted || {};
    var first = sub.name ? String(sub.name).split(/\s+/)[0] : '';
    var biz = this.business().name || (this.lang === 'en' ? 'The business' : 'Der Betrieb');
    var kids = [
      el('div', { class: 'ok', 'aria-hidden': 'true' }, svg(ICON_CHECK)),
      el('h3', { class: 'h', tabindex: '-1', 'data-focus-heading': '', text: first ? fmt(t.thanks_title_named, { name: first }) : t.thanks_title }),
      el('p', { class: 'hint', role: 'status', text: fmt(t.thanks_body, { biz: biz }) })
    ];
    var plain = sub.kind === 'contact';
    if (plain) kids[2] = el('p', { class: 'hint', role: 'status', text: fmt(t.c_thanks_body, { biz: biz }) });
    if (sub.reference) {
      kids.push(el('div', { class: 'sum' }, [el('b', { text: t.reference }), el('span', { class: 'ref', text: sub.reference })]));
    }
    if (!plain) kids.push(el('div', { class: 'sum' }, [
      el('b', { text: (s.job && s.job.label) || '' }),
      el('span', { text: sub.range ? (sub.rangeLabel || t.your_estimate) + ': ' + sub.range : t.price_visit })
    ]));
    kids.push(this.contactBlock(t.reach_q));
    if (!plain && s.photos.length) {
      kids.push(el('div', { class: 'photos' }, [
        el('p', { class: 'hint', text: t.thanks_photos }),
        el('ul', null, s.photos.map(function (p) { return el('li', { text: p }); }))
      ]));
    }
    kids.push(el('div', { class: 'nav' }, [
      el('button', { type: 'button', class: 'btn sec', onclick: function () { self.restart(); } }, plain ? t.c_restart : t.restart)
    ]));
    return el('div', null, kids);
  };

  Widget.prototype.restart = function () {
    var s = this.state;
    var plain = !!(s.submitted && s.submitted.kind === 'contact');
    s.answers = {}; s.estimate = null; s.estimateError = null; s.contact = {}; s.errors = {};
    s.submitted = null; s.submissionIds = {}; s.qi = 0; s.search = ''; s.draft = null;
    this.interacted = true;
    if (plain) { this.go(s.formOnly || !s.jobs.length ? 'cform' : 'pick'); return; }
    if (s.single) { s.job = null; this.pickJob(s.jobs[0]); return; }
    s.job = null;
    this.go('pick');
  };

  /* ---------------------------------------------------------------- mount */

  function mount(node) {
    if (!node || node.nodeType !== 1 || node.__smRechner || node.shadowRoot) return node && node.__smRechner || null;
    node.__smRechner = true;
    node.__smRechner = new Widget(node);
    return node.__smRechner;
  }

  function scan(rootNode) {
    var list = (rootNode || document).querySelectorAll('[data-sm-rechner]');
    for (var i = 0; i < list.length; i++) mount(list[i]);
  }

  window.SMRechner = { version: '1', mount: mount, scan: scan };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { scan(); });
  } else {
    scan();
  }
})();
