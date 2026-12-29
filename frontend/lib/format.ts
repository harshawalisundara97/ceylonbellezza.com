export function formatCurrency(amount: number): string {
  const rounded = Math.round(amount);
  const withSeparators = rounded.toLocaleString("en-US");
  return `Rs. ${withSeparators}`;
}

/** With cents when there are any, for receipts and takings. */
export function formatMoney(amount: number): string {
  const digits = Number.isInteger(amount) ? 0 : 2;
  return `Rs. ${amount.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: 2 })}`;
}
