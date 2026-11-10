// Display helpers. Values arrive as strings ("16000.00") and are only
// converted to numbers here, for showing them.

const money = new Intl.NumberFormat("he-IL", { style: "currency", currency: "ILS" });
const decimal = new Intl.NumberFormat("he-IL", { maximumFractionDigits: 2 });

export function formatMoney(value: string): string {
  return money.format(Number(value));
}

export function formatNumber(value: string): string {
  return decimal.format(Number(value));
}

export function formatDate(isoDate: string): string {
  return new Date(isoDate).toLocaleDateString("he-IL");
}
