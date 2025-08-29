from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any
import uvicorn
from fastapi.middleware.cors import CORSMiddleware

# Import your existing MCP functions
from mcp.server.fastmcp import FastMCP
import sys

# Initialize your existing MCP server logic
try:
    mcp = FastMCP("PH Tax Calculator 2025")
except Exception as e:
    print(f"Failed to initialize MCP server: {e}", file=sys.stderr)
    sys.exit(1)

# Your existing functions (copied from your MCP server)
def build_sss_table(min_msc: int = 5000, max_msc: int = 35000, step: int = 500):
    """Build SSS contribution table programmatically."""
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

def calculate_pagibig(monthly_salary: float) -> dict:
    """Calculate Pag-IBIG contributions."""
    if monthly_salary <= 1500:
        employee = monthly_salary * 0.01
        employer = monthly_salary * 0.02
    else:
        employee = 200.0
        employer = 200.0
    total = employee + employer
    return {
        "Employee": round(employee, 2),
        "Employer": round(employer, 2),
        "Total": round(total, 2)
    }

def calculate_philhealth(monthly_salary: float) -> dict:
    """Calculate PhilHealth contributions."""
    ph_base = max(10000, min(monthly_salary, 100000))
    total = ph_base * 0.05
    employee = round(total / 2, 2)
    employer = round(total / 2, 2)
    return {
        "Employee": employee,
        "Employer": employer,
        "Total": round(total, 2)
    }

def calculate_sss(monthly_salary: float) -> dict:
    """Calculate SSS contributions."""
    for row in SSS_TABLE_2025:
        min_sal, max_sal, msc, employer, employee, total = row
        if min_sal <= monthly_salary <= max_sal:
            return {
                "MSC": msc,
                "Employee": round(employee, 2),
                "Employer": round(employer, 2),
                "Total": round(total, 2)
            }
    return {
        "MSC": 0.0,
        "Employee": 0.0,
        "Employer": 0.0,
        "Total": 0.0
    }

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

def calculate_tax_and_totals(
    monthly_salary: float,
    sss_employee: float,
    philhealth_employee: float,
    pagibig_employee: float
) -> dict:
    """Calculate taxable income, tax, deductions, and net salary."""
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

# FastAPI app
app = FastAPI(
    title="PH Tax Calculator API",
    description="Philippine Tax and Contribution Calculator for Dify Integration",
    version="1.0.0"
)

# Add CORS middleware for Dify integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models for request/response
class SalaryInput(BaseModel):
    monthly_salary: float = Field(..., description="Monthly salary amount", gt=0)

class ContributionResponse(BaseModel):
    Employee: float
    Employer: float
    Total: float

class SSContributionResponse(BaseModel):
    MSC: float
    Employee: float
    Employer: float
    Total: float

class TaxCalculationInput(BaseModel):
    monthly_salary: float = Field(..., description="Monthly salary amount", gt=0)
    sss_employee: float = Field(..., description="SSS employee contribution")
    philhealth_employee: float = Field(..., description="PhilHealth employee contribution")
    pagibig_employee: float = Field(..., description="Pag-IBIG employee contribution")

class TaxCalculationResponse(BaseModel):
    taxable_income: float = Field(..., alias="Taxable Income")
    withholding_tax: float = Field(..., alias="Withholding Tax")
    total_deductions: float = Field(..., alias="Total Deductions")
    net_salary: float = Field(..., alias="Net Salary")

class ComprehensiveCalculationResponse(BaseModel):
    monthly_salary: float
    contributions: Dict[str, Dict[str, float]]
    tax_details: Dict[str, float]
    summary: Dict[str, float]

# API Endpoints
@app.get("/")
async def root():
    return {"message": "PH Tax Calculator API", "status": "running"}

@app.post("/calculate/pagibig", response_model=ContributionResponse)
async def api_calculate_pagibig(salary: SalaryInput):
    """Calculate Pag-IBIG contributions"""
    try:
        result = calculate_pagibig(salary.monthly_salary)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/calculate/philhealth", response_model=ContributionResponse)
async def api_calculate_philhealth(salary: SalaryInput):
    """Calculate PhilHealth contributions"""
    try:
        result = calculate_philhealth(salary.monthly_salary)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/calculate/sss", response_model=SSContributionResponse)
async def api_calculate_sss(salary: SalaryInput):
    """Calculate SSS contributions"""
    try:
        result = calculate_sss(salary.monthly_salary)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/calculate/tax")
async def api_calculate_tax(tax_input: TaxCalculationInput):
    """Calculate withholding tax and net salary"""
    try:
        result = calculate_tax_and_totals(
            tax_input.monthly_salary,
            tax_input.sss_employee,
            tax_input.philhealth_employee,
            tax_input.pagibig_employee
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/calculate/comprehensive", response_model=ComprehensiveCalculationResponse)
async def api_calculate_comprehensive(salary: SalaryInput):
    """Calculate all contributions, taxes, and net salary in one call"""
    try:
        monthly_salary = salary.monthly_salary
        
        # Calculate all contributions
        pagibig = calculate_pagibig(monthly_salary)
        philhealth = calculate_philhealth(monthly_salary)
        sss = calculate_sss(monthly_salary)
        
        # Calculate tax and totals
        tax_details = calculate_tax_and_totals(
            monthly_salary,
            sss["Employee"],
            philhealth["Employee"],
            pagibig["Employee"]
        )
        
        # Prepare response
        response = {
            "monthly_salary": monthly_salary,
            "contributions": {
                "SSS": sss,
                "PhilHealth": philhealth,
                "Pag-IBIG": pagibig
            },
            "tax_details": tax_details,
            "summary": {
                "gross_salary": monthly_salary,
                "total_employee_contributions": round(
                    sss["Employee"] + philhealth["Employee"] + pagibig["Employee"], 2
                ),
                "total_employer_contributions": round(
                    sss["Employer"] + philhealth["Employer"] + pagibig["Employer"], 2
                ),
                "withholding_tax": tax_details["Withholding Tax"],
                "total_deductions": tax_details["Total Deductions"],
                "net_salary": tax_details["Net Salary"]
            }
        }
        
        return response
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# Health check endpoint for Dify
@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "PH Tax Calculator API"}

# OpenAPI schema endpoint (useful for Dify integration)
@app.get("/openapi.json")
async def get_openapi():
    return app.openapi()

if __name__ == "__main__":
    uvicorn.run(
        "main:app",  # Replace "main" with your filename
        host="0.0.0.0",
        port=8000,
        reload=True
    )