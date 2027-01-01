import { useAuth } from '../contexts/AuthContext';
import { isBusinessOwner } from '../utils/staff';

/** True for the business itself, false for its employees. Exports, bank data
 *  and settings are shown only to the owner; the server refuses them too. */
export default function useIsBoss() {
  return isBusinessOwner(useAuth().user);
}
