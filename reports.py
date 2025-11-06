# reports.py
from typing import Dict, List

# === Queryable items in the app (Area vs U.S.) ===
# Heuristics use FRED series/search; many are state/national only.
REPORT_CATALOG: Dict[str, dict] = {
    # Labor market – availability / tightness
    "Unemployment Rate (SA, %)": {
        "area_search": {
            "search_text_tpl": "{area} unemployment rate seasonally adjusted metropolitan statistical area",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Unemployment Rate"],
            "units_like": "%",
        },
        "us_search": {
            "search_text": "United States unemployment rate seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Unemployment Rate"],
            "units_like": "%",
        }
    },
    "Labor Force Participation Rate": {
        "area_search": {  # metro rarely available → try state; else US
            "search_text_tpl": "Labor Force Participation Rate {area}",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Labor Force Participation Rate"],
            "units_like": "%",
            "fallback": "state_or_us",
        },
        "us_search": {
            "search_text": "Labor Force Participation Rate United States",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Labor Force Participation Rate"],
            "units_like": "%",
        }
    },

    # Employment level, hours, wages
    "Total Nonfarm Employment (SA, Thous)": {
        "area_search": {
            "search_text_tpl": "{area} all employees total nonfarm seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["All Employees", "Total Nonfarm"],
            "units_like": "Thousands",
        },
        "us_search": {
            "search_text": "All Employees Total Nonfarm United States seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["All Employees", "Total Nonfarm"],
            "units_like": "Thousands",
        }
    },
    "Manufacturing Employment (SA, Thous)": {
        "area_search": {
            "search_text_tpl": "{area} all employees manufacturing seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["All Employees", "Manufacturing"],
            "units_like": "Thousands",
        },
        "us_search": {
            "search_text": "All Employees Manufacturing United States seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["All Employees", "Manufacturing"],
            "units_like": "Thousands",
        }
    },
    "AHE – Manufacturing (Avg Hourly Earnings)": {
        "area_search": {  # mostly state/US
            "search_text_tpl": "Average Hourly Earnings Manufacturing {area}",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Average Hourly Earnings", "Manufacturing"],
            "units_like": "Dollars",
            "fallback": "state_or_us",
        },
        "us_search": {
            "search_text": "Average Hourly Earnings of All Employees Manufacturing United States",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Average Hourly Earnings", "Manufacturing"],
            "units_like": "Dollars",
        }
    },
    "AWH – Manufacturing (Avg Weekly Hours)": {
        "area_search": {  # mostly state/US
            "search_text_tpl": "Average Weekly Hours Manufacturing {area}",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Average Weekly Hours", "Manufacturing"],
            "units_like": "Hours",
            "fallback": "state_or_us",
        },
        "us_search": {
            "search_text": "Average Weekly Hours of All Employees Manufacturing United States",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Average Weekly Hours", "Manufacturing"],
            "units_like": "Hours",
        }
    },

    # Tightness / turnover
    "JOLTS: Job Openings (SA, Thous)": {
        "area_search": {  # metro not available → try state, else US
            "search_text_tpl": "{area} job openings jolts seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Job Openings"],
            "units_like": "Thousands",
            "fallback": "state_or_us",
        },
        "us_search": {
            "search_text": "Job Openings: Total Nonfarm United States seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Job Openings"],
            "units_like": "Thousands",
        }
    },
    "JOLTS: Quits Rate (%)": {
        "area_search": {  # primarily national; limited states
            "search_text_tpl": "Quits Rate Manufacturing {area}",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Quits", "Rate"],
            "units_like": "Percent",
            "fallback": "state_or_us",
        },
        "us_search": {
            "search_text": "Quits Rate: Manufacturing United States",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Quits", "Rate"],
            "units_like": "Percent",
        }
    },

    # Prices / costs
    "CPI: All Items (SA, 1982-84=100)": {
        "area_search": {
            "search_text_tpl": "{area} consumer price index all items seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Consumer Price Index", "All Items"],
            "units_like": "Index",
        },
        "us_search": {
            "search_text": "Consumer Price Index for All Urban Consumers: All Items in U.S. City Average seasonally adjusted",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Consumer Price Index", "All Items"],
            "units_like": "Index",
        }
    },
    "Employment Cost Index (W&S – Manufacturing)": {
        "area_search": {  # US/industry only in practice
            "search_text_tpl": "Employment Cost Index wages and salaries manufacturing {area}",
            "filters": {"observation_frequency": "Q"},
            "must_have": ["Employment Cost Index", "Wages", "Salaries", "Manufacturing"],
            "units_like": "Index",
            "fallback": "us_only",
        },
        "us_search": {
            "search_text": "Employment Cost Index: Wages and Salaries: Manufacturing United States",
            "filters": {"observation_frequency": "Q"},
            "must_have": ["Employment Cost Index", "Wages", "Salaries", "Manufacturing"],
            "units_like": "Index",
        }
    },
    "Producer Price Index – Manufacturing": {
        "area_search": {  # industry/national
            "search_text_tpl": "Producer Price Index Manufacturing {area}",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Producer Price Index"],
            "units_like": "Index",
            "fallback": "us_only",
        },
        "us_search": {
            "search_text": "Producer Price Index by Industry: Manufacturing United States",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Producer Price Index"],
            "units_like": "Index",
        }
    },

    # Output / utilization
    "Industrial Production: Manufacturing (SA)": {
        "area_search": {  # national
            "search_text_tpl": "Industrial Production Manufacturing {area}",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Industrial Production", "Manufacturing"],
            "units_like": "Index",
            "fallback": "us_only",
        },
        "us_search": {
            "search_text": "Industrial Production: Manufacturing United States",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Industrial Production", "Manufacturing"],
            "units_like": "Index",
        }
    },
    "Capacity Utilization – Manufacturing (%)": {
        "area_search": {  # national
            "search_text_tpl": "Capacity Utilization Manufacturing {area}",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Capacity Utilization", "Manufacturing"],
            "units_like": "Percent",
            "fallback": "us_only",
        },
        "us_search": {
            "search_text": "Capacity Utilization: Manufacturing United States",
            "filters": {"observation_frequency": "M"},
            "must_have": ["Capacity Utilization", "Manufacturing"],
            "units_like": "Percent",
        }
    },

    # Housing / population (regional competitiveness)
    "Building Permits: Total Units (NSA)": {
        "area_search": {
            "search_text_tpl": "{area} building permits total units",
            "filters": {},
            "must_have": ["Building Permits"],
            "units_like": "Units",
        },
        "us_search": {
            "search_text": "New Private Housing Units Authorized by Building Permits for the United States",
            "filters": {},
            "must_have": ["Building Permits"],
            "units_like": "Units",
        }
    },
    "Home Prices (Index)": {
        "area_search": {
            "search_text_tpl": "{area} home price index seasonally adjusted",
            "filters": {},
            "must_have": ["Home Price Index"],
            "units_like": "Index",
        },
        "us_search": {
            "search_text": "United States home price index seasonally adjusted",
            "filters": {},
            "must_have": ["Home Price Index"],
            "units_like": "Index",
        }
    },
    "Resident Population": {
        "area_search": {  # annual or monthly depending on series
            "search_text_tpl": "Resident Population {area}",
            "filters": {},
            "must_have": ["Resident Population"],
            "units_like": "Persons",
            "fallback": "state_or_us",
        },
        "us_search": {
            "search_text": "Resident Population United States",
            "filters": {},
            "must_have": ["Resident Population"],
            "units_like": "Persons",
        }
    },
}

# === HR reference (for the popup). Not executed directly. ===
HR_REPORTS: List[dict] = [
    {"name": "Unemployment Rate (SA, %)", "how": "Search: “Unemployment Rate {State/Metro} SA”",
     "what": "Share of labor force unemployed (LAUS).",
     "why": "Hiring difficulty & wage pressure signal.", "geographies": "US • State • Metro • County (some)",
     "pairs": "Job Openings (JOLTS), Labor Force Participation"},
    {"name": "Total Nonfarm Employment (SA, Thous)", "how": "Search: “All Employees Total Nonfarm {State/Metro} SA”",
     "what": "Payroll employment across sectors (CES).",
     "why": "Regional momentum; benchmark site headcount.", "geographies": "US • State • Metro (major)",
     "pairs": "Manufacturing Employment, Avg Weekly Hours"},
    {"name": "Manufacturing Employment (SA, Thous)", "how": "Search: “All Employees Manufacturing {State/Metro} SA”",
     "what": "Payroll jobs in manufacturing (CES).",
     "why": "Competition for skilled production labor.", "geographies": "US • State • many Metros",
     "pairs": "AHE – Manufacturing, Industrial Production"},
    {"name": "CPI: All Items (SA, 1982-84=100)", "how": "Search: “CPI All Items SA {US/Region/Metro}”",
     "what": "Consumer inflation index (CPI-U).",
     "why": "Anchor for real wages/COLA; COL comparisons.", "geographies": "US • Region • ~20 Metros",
     "pairs": "Employment Cost Index, AHE – Manufacturing"},
    {"name": "JOLTS: Job Openings (SA, Thous)", "how": "Search: “Job Openings Total Nonfarm US (or Manufacturing)”",
     "what": "Open positions (JOLTS).",
     "why": "Labor market tightness; hiring lead time.", "geographies": "US • limited States • no Metro",
     "pairs": "Quits Rate, Unemployment Rate"},
    {"name": "Home Prices (Index)", "how": "Search: “Home Price Index {Metro/State} SA (FHFA or Case-Shiller)”",
     "what": "Home value changes.",
     "why": "Affordability/relocation pressure; retention.", "geographies": "US • State • major Metros",
     "pairs": "Housing Permits, CPI (Shelter)"},
    {"name": "Building Permits: Total Units (NSA)", "how": "Search: “Building Permits Total Units {US/State/Metro}”",
     "what": "New private housing units authorized.",
     "why": "Growth & migration proxy; supply pipeline.", "geographies": "US • State • many Metros",
     "pairs": "Home Prices, Population"},
    {"name": "Industrial Production: Manufacturing (SA)", "how": "Search: “Industrial Production: Manufacturing”",
     "what": "Real output of manufacturing.",
     "why": "Demand signal; capacity/hiring pressure.", "geographies": "US (industry detail)",
     "pairs": "Manufacturing Employment, Avg Weekly Hours"},
    {"name": "AHE – Manufacturing (Avg Hourly Earnings)", "how": "Search: “Average Hourly Earnings Manufacturing {US/State}”",
     "what": "Average pay per hour in manufacturing.",
     "why": "Direct wage inflation for comp budgets.", "geographies": "US • State",
     "pairs": "ECI, CPI, Manufacturing Employment"},
    {"name": "AWH – Manufacturing (Avg Weekly Hours)", "how": "Search: “Average Weekly Hours Manufacturing {US/State}”",
     "what": "Hours worked per week.",
     "why": "OT pressure; staffing vs OT tradeoff.", "geographies": "US • State",
     "pairs": "Industrial Production, Job Openings"},
    {"name": "Employment Cost Index (W&S – Manufacturing)", "how": "Search: “ECI Wages and Salaries Manufacturing”",
     "what": "Change in wages/salaries for manufacturing.",
     "why": "Gold-standard comp trend for budgets.", "geographies": "US (industry/occupation)",
     "pairs": "CPI, AHE – Manufacturing"},
    {"name": "Producer Price Index – Manufacturing", "how": "Search: “Producer Price Index by Industry Manufacturing”",
     "what": "Factory-gate price changes.",
     "why": "Cost pressure and affordability context.", "geographies": "US • Industry",
     "pairs": "ECI, CPI"},
    {"name": "Labor Force Participation Rate", "how": "Search: “Labor Force Participation Rate {US/State}”",
     "what": "Share of population in labor force.",
     "why": "Latent supply; training/reskilling signal.", "geographies": "US • State",
     "pairs": "Unemployment Rate, Population"},
    {"name": "Resident Population", "how": "Search: “Resident Population {State/Metro}”",
     "what": "Population level/time series.",
     "why": "Labor pool size/growth; footprint planning.", "geographies": "US • State • Metro",
     "pairs": "Housing Permits, Unemployment Rate"},
]
