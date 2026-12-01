import { isSubscriptionExpired, SUBSCRIPTION_EXPIRED_URL } from "./subscriptionExpiry";

let navigatingToExpiryNotice = false;

export async function fetchAgentApi(input: RequestInfo | URL, init?: RequestInit) {
  const response = await fetch(input, init);
  if (response.status === 403 && !navigatingToExpiryNotice) {
    const payload = await response.clone().json().catch(() => null);
    if (isSubscriptionExpired(response.status, payload?.detail) && !navigatingToExpiryNotice) {
      navigatingToExpiryNotice = true;
      window.location.replace(SUBSCRIPTION_EXPIRED_URL);
    }
  }
  return response;
}
