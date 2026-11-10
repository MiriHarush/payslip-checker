// The shapes of the data the backend sends and receives.
// They mirror the Pydantic models in backend/schemas.py.
//
// Note: Python Decimal values (money, hours, days) arrive in JSON as strings,
// e.g. "16000.00" - so they are `string` here, not `number`. Keeping them as
// strings means no rounding errors in the browser either.

/** Response of POST /payslips -> the extracted payslip data. */
export interface Payslip {
  period_month: number;
  period_year: number;

  employment_start_date: string; // "2014-06-01"
  job_percentage: string;
  tax_credit_points: string;

  work_days: number;
  regular_hours: string;

  base_salary: string;
  hourly_rate: string;
  overtime_125_hours: string;
  overtime_125_amount: string;
  overtime_150_hours: string;
  overtime_150_amount: string;
  travel_allowance: string;
  gross_total: string;

  income_tax: string;
  national_insurance: string;
  health_tax: string;
  pension_employee: string;
  total_deductions: string;

  net_pay: string;

  pensionable_salary: string;
  pension_employer: string;
  severance_employer: string;

  vacation_days_previous_balance: string;
  vacation_days_accrued: string;
  vacation_days_used: string;
  vacation_days_balance: string;
  sick_days_previous_balance: string;
  sick_days_accrued: string;
  sick_days_used: string;
  sick_days_balance: string;
}

export interface PayslipAnalysis {
  payslip: Payslip;
  redacted_text: string; // exactly what was sent to the LLM
  hidden_fields: string[]; // e.g. ["[NAME_1]", "[ID_1]"]
}

export interface ChatRequest {
  document: string;
  question: string;
}

export interface ChatSource {
  document: string;
  section_number: number;
  title: string;
  text: string;
  similarity: number;
}

export interface ChatResponse {
  answer: string;
  sources: ChatSource[];
}

