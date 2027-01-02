import React from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';

/** State of a link from the customer list to a customer page: the entry
 *  below that page is the list, with its search and place. */
export const FROM_LIST = { fromList: true };

/** "Kunden" on the customer page: one step back when the person came from
 *  the list, so search, tab and scroll position are still there. */
export default function ListBack({ children, ...rest }) {
  const from = useLocation().state?.fromList;
  const navigate = useNavigate();
  const back = (e) => {
    if (!from || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    navigate(-1);
  };
  return <Link to="/customers" onClick={back} {...rest}>{children}</Link>;
}
