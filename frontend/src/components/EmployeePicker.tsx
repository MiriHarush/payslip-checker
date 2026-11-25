import { formatMoney } from "@/lib/format";
import type { SampleEmployee } from "@/lib/types";

/** A grid of synthetic employees; one is picked at a time. */
export default function EmployeePicker({
  employees,
  selectedId,
  onSelect,
}: {
  employees: SampleEmployee[];
  selectedId: string | null;
  onSelect: (employee: SampleEmployee) => void;
}) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {employees.map((employee) => {
        const selected = employee.id === selectedId;
        return (
          <button
            key={employee.id}
            onClick={() => onSelect(employee)}
            className={`flex items-center gap-3 rounded-2xl border p-4 text-right transition ${
              selected
                ? "border-teal-700 bg-teal-50 ring-1 ring-teal-700"
                : "border-stone-200 bg-white hover:border-stone-400"
            }`}
          >
            <span
              className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-base font-semibold ${
                selected ? "bg-teal-700 text-white" : "bg-stone-100 text-stone-600"
              }`}
            >
              {employee.first_name[0]}
            </span>
            <span className="min-w-0">
              <span className="block truncate font-medium">{employee.first_name}</span>
              <span className="block text-xs leading-5 text-stone-500">
                ותק {employee.seniority_years} שנים
                <br />
                בסיס {formatMoney(employee.base_salary)}
              </span>
            </span>
          </button>
        );
      })}
    </div>
  );
}
