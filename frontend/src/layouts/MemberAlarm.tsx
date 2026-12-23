import SosAlarm from "../components/SosAlarm";
import { useSession } from "../session";

// The SOS alarm, for any login that looks after someone (an earner or a caregiver). Every
// layout has it, so an SOS rings on whichever page is open: also on the public pages, and
// for someone who is a parent in one family and looks after another.
export default function MemberAlarm() {
  const { me } = useSession();
  return me?.roles.some((r) => r.role !== "parent") ? <SosAlarm /> : null;
}
