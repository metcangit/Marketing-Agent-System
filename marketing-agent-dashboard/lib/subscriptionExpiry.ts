export const SUBSCRIPTION_EXPIRED_MESSAGE = "Your subscription has expired";
export const SUBSCRIPTION_EXPIRED_URL = "/websites?subscription=expired";

export function isSubscriptionExpired(status: number, detail: unknown) {
  return status === 403 && detail === SUBSCRIPTION_EXPIRED_MESSAGE;
}
