import React from 'react';
import { Link } from 'react-router-dom';
import useIsBoss from '../hooks/useIsBoss';

/**
 * A link to a page only the business itself may open: plan, settings. Office
 * staff works on the same screens but has no access to those, so for them it
 * is not there, or with `keep` it is the same text without a link.
 */
export default function OwnerLink({ keep, children, to, title, onClick, ...rest }) {
  const boss = useIsBoss();
  if (boss) return <Link to={to} title={title} onClick={onClick} {...rest}>{children}</Link>;
  return keep ? <span {...rest}>{children}</span> : null;
}
