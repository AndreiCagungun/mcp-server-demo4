from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, JSONResponse
from mcp.server.fastmcp import FastMCP
import json
import asyncio
import sys

# Initialize MCP
try:
    mcp = FastMCP("PH Tax Calculator 2025")
except Exception as e:
    print(f"Failed to initialize MCP server: {e}", file=sys.stderr)
    sys.exit(1)

# -------------------------------
# SSS TABLE Generator
# -------------------------------
def build_sss_table(min_msc: int = 5000, max_msc: int = 35000, step: int = 500):
    rows = []
    msc = min_msc
    while msc <= max_msc:
        if msc == min_msc:
            min_sal = 0.0
            max_sal = min_msc + 249.99
        elif msc == max_msc:
            min_sal = msc - 250.0
            max_sal = float("inf")
        else:
            min_sal = msc - 250.0
            max_sal = msc + 249.99

        employee = round(msc * 0.05, 2)
        breakpoint_msc = 20500
        employer_extra = 10.0 if msc < breakpoint_msc else 30.0
        employer = round(msc * 0.10 + employer_extra, 2)
        total = round(employee + employer, 2)

        rows.append((min_sal, max_sal, msc, employer, employee, total))
        msc += step
    return rows


SSS_TABLE_2025 = build_sss_table()


@mcp.tool()
def calculate_pagibig(monthly_salary: float) -> dict:
    if monthly_salary <= 1500:
        employee = monthly_salary * 0.01
        employer = monthly_salary * 0.02
    else:
        employee = 200.0
        employer = 200.0
    total = employee + employer
    return {"Employee": round(employee, 2), "Employer": round(employer, 2), "Total": round(total, 2)}


@mcp.tool()
def calculate_philhealth(monthly_salary: float) -> dict:
    ph_base = max(10000, min(monthly_salary, 100000))
    total = ph_base * 0.05
    employee = round(total / 2, 2)
    employer = round(total / 2, 2)
    return {"Employee": employee, "Employer": employer, "Total": round(total, 2)}


@mcp.tool()
def calculate_sss(monthly_salary: float) -> dict:
    for row in SSS_TABLE_2025:
        min_sal, max_sal, msc, employer, employee, total = row
        if min_sal <= monthly_salary <= max_sal:
            return {"MSC": msc, "Employee": round(employee, 2), "Employer": round(employer, 2), "Total": round(total, 2)}
    return {"MSC": 0.0, "Employee": 0.0, "Employer": 0.0, "Total": 0.0}


def calculate_withholding_tax(taxable_income: float) -> float:
    if taxable_income <= 20833:
        tax = 0.0
    elif taxable_income <= 33332:
        tax = (taxable_income - 20833) * 0.15
    elif taxable_income <= 66667:
        tax = 1875 + (taxable_income - 33333) * 0.20
    elif taxable_income <= 166667:
        tax = 8541.80 + (taxable_income - 66667) * 0.25
    elif taxable_income <= 666667:
        tax = 33541.80 + (taxable_income - 166667) * 0.30
    else:
        tax = 183541.80 + (taxable_income - 666667) * 0.35
    return round(tax, 2)


@mcp.tool()
def calculate_tax_and_totals(monthly_salary: float, sss_employee: float, philhealth_employee: float, pagibig_employee: float) -> dict:
    total_employee_contrib = sss_employee + philhealth_employee + pagibig_employee
    taxable_income = monthly_salary - total_employee_contrib
    tax = calculate_withholding_tax(taxable_income)
    total_deductions = round(total_employee_contrib + tax, 2)
    net_salary = round(monthly_salary - total_deductions, 2)
    return {
        "Taxable Income": round(taxable_income, 2),
        "Withholding Tax": tax,
        "Total Deductions": total_deductions,
        "Net Salary": net_salary
    }


# 👇 This is the FastAPI app Dify connects to
app = mcp.streamable_http_app