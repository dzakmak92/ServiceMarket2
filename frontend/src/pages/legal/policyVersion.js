/**
 * One version for the AGB, the privacy policy and the AVV, because a signup
 * consents to all three at once and records this string. It was hard-coded
 * in four places (two pages, the sign-up form, the cookie context), so a
 * change to the text could leave the recorded version pointing at the old one.
 *
 * Bump it whenever any of the three texts changes in substance.
 */
export const POLICY_VERSION = '2.0-draft-2026-12-22';
export const POLICY_DATE = '2026-12-22';
