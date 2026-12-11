"""
All-In-One Model Context Protocol (MCP) Server for kprsnt.in: My Site, My Data & AI Eco.
Speaks Model Context Protocol (MCP) JSON-RPC 2.0 and negotiates the spec
version with each client (2024-11-05 up to 2025-11-25, see api/mcp_protocol.py).
Compatible with Claude Desktop, Cursor, Antigravity, and remote SSE / HTTP clients.
"""

import re
import json
import logging
from typing import Dict, Any, List
from datetime import datetime
from pathlib import Path

try:
    from api.mcp_protocol import (
        LATEST_PROTOCOL_VERSION, negotiate_protocol_version, tool_result, with_tool_metadata,
    )
except ImportError:
    from mcp_protocol import (
        LATEST_PROTOCOL_VERSION, negotiate_protocol_version, tool_result, with_tool_metadata,
    )

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
TELEMETRY_PATH = BASE_DIR / "job_data" / "ecosystem_telemetry.json"
AI_ECO_BLOGS_DIR = BASE_DIR / "AI_Eco_Blogs"
SWARM_DIR = BASE_DIR / "ecosystem_swarm"
SWARM_MEMORY_PATH = SWARM_DIR / "memory.md"
SWARM_DAILY_DIR = SWARM_DIR / "daily_views"
SWARM_WEEKLY_DIR = SWARM_DIR / "weekly_meetings"
BLOG_INPUTS_DIR = BASE_DIR / "blog_inputs"
BLOG_DATA_DIR = BASE_DIR / "blog_data"

# Strict identifier patterns for swarm memory lookups (SEC-1: unvalidated
# date/week arguments allowed unauthenticated path traversal).
SWARM_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SWARM_WEEK_RE = re.compile(r"^\d{4}-W\d{2}$")


def _safe_swarm_target(base_dir: Path, raw_name: Any, pattern: re.Pattern) -> "Path | None":
    """Return a resolved swarm-file path only if ``raw_name`` is a strict
    identifier that stays inside ``base_dir``. Otherwise None."""
    if not isinstance(raw_name, str):
        return None
    name = raw_name.strip()
    if not pattern.match(name):
        return None
    base = base_dir.resolve()
    target = (base_dir / f"{name}.md").resolve()
    if base not in target.parents:
        return None
    return target


def parse_strategic_roadmap(text: str) -> List[str]:
    """Extract prioritized goals from the 'Next-Week Strategic Roadmap' section only.

    Ignores other sections (e.g. architecture reviews). Extracted so tests
    exercise the production parser instead of a copy (audit T3).
    """
    marker = "## 🎯 Next-Week Strategic Roadmap"
    if marker not in text:
        return []
    roadmap_part = text.split(marker, 1)[1]
    if "\n## " in roadmap_part:
        roadmap_part = roadmap_part.split("\n## ", 1)[0]
    goals = []
    for line in roadmap_part.splitlines():
        m = re.match(r'^(\d+\.|[-*])\s+(.*)', line.strip())
        if m and m.group(2).strip():
            goals.append(m.group(2).strip())
    return goals

try:
    from api.data.case_studies import get_all_case_studies, get_case_study, get_structured_hiring_evidence, PROJECT_CASE_STUDIES
except ImportError:
    try:
        from data.case_studies import get_all_case_studies, get_case_study, get_structured_hiring_evidence, PROJECT_CASE_STUDIES
    except ImportError:
        get_all_case_studies = lambda *args: []
        get_case_study = lambda *args: None
        get_structured_hiring_evidence = lambda *args: {}
        PROJECT_CASE_STUDIES = {}


# Safely import master portfolio constants
try:
    from api.data.projects import PROJECTS
except ImportError:
    try:
        from data.projects import PROJECTS
    except ImportError:
        PROJECTS = []

try:
    from api.resume_data import CONTACT, EDUCATION, RESUME_DATA_AI_ENGINEER
except ImportError:
    try:
        from resume_data import CONTACT, EDUCATION, RESUME_DATA_AI_ENGINEER
    except ImportError:
        CONTACT = {
            "name": "Prashanth Kumar Kadasi",
            "email": "interview@kprsnt.in",
            "location": "Hyderabad, Telangana, India",
            "website": "kprsnt.in",
            "github": "github.com/kprsnt2",
            "linkedin": "linkedin.com/in/prashanth-kumar-kadasi-b5281765"
        }
        EDUCATION = {
            "degree": "M. Pharmacy - Pharmaceutical Analysis and Quality Assurance",
            "institution": "Anurag Group of Institutions (JNTUH)",
            "details": "May 2012"
        }
        RESUME_DATA_AI_ENGINEER = {}

# What the public MCP tools return as contact details: the site address, and
# never a phone number. The personal address and phone stay on the resume.
PUBLIC_CONTACT = {k: v for k, v in CONTACT.items() if k != "phone"}
PUBLIC_CONTACT["email"] = "interview@kprsnt.in"


# ═══════════════════════════════════════════════════════════════
# ALL-IN-ONE MCP TOOLS SPECIFICATION
# ═══════════════════════════════════════════════════════════════

MCP_TOOLS = [
    # ── 1. MY SITE TOOLS ──
    {
        "name": "get_site_overview",
        "description": "Returns a comprehensive overview of kprsnt.in, including site architecture, live endpoints, available routes, interactive tools (RAG AI Chat, MCP Playground, Telemetry Dashboard, Terminal CLI), and developer branding.",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "get_site_projects",
        "description": "Searches and filters Prashanth's featured engineering projects (e.g. Project Awakening [long-horizon autonomous multi-agent run], AgentSwarm, JobAgents, BugAgents, Agent Cosmos, mSeat, BrandXY 20B fine-tuning, MyLocalCLI, rAsh Score). Filter by search keyword, technology tag, or category.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search keyword (e.g. 'awakening', 'cosmos', 'jobagents', 'mcp', 'agent', 'typescript', 'python', 'huggingface')"
                },
                "tag": {
                    "type": "string",
                    "description": "Filter by exact tag (e.g. 'Multi-Agent', 'MCP', 'TypeScript', 'LLM', 'AI Swarms')"
                },
                "featured_only": {
                    "type": "boolean",
                    "description": "If true, returns only flagship featured projects"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of projects to return (default: 10, max: 50)"
                }
            }
        }
    },

    # ── 2. MY DATA TOOLS ──
    {
        "name": "get_my_profile",
        "description": "Returns Prashanth Kumar Kadasi's verified professional profile, current role, location, verified contact info, GitHub/LinkedIn/HuggingFace links, and academic credentials (M.Pharm JNTUH).",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "get_my_resume",
        "description": "Returns Prashanth's complete professional resume data, including 3+ years of enterprise data analytics, independent AI R&D, work history at Black Piano and Pi Software Solutions, key highlights, and full project descriptions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "section": {
                    "type": "string",
                    "enum": ["all", "summary", "experiences", "skills", "projects", "education"],
                    "description": "Optional specific resume section to return"
                }
            }
        }
    },
    {
        "name": "get_my_skills",
        "description": "Returns Prashanth's verified multi-disciplinary skills matrix categorized across Multi-Agent Systems, AI/LLM Engineering, Data & SQL Analytics, BI & Dashboards, and Cloud/Infra.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": ["all", "agents", "ai_llm", "data_sql", "bi_viz", "cloud_infra"],
                    "description": "Filter by specific skill domain"
                }
            }
        }
    },
    {
        "name": "evaluate_job_match",
        "description": "Evaluates candidate-role alignment for a target job title or job description requirements against Prashanth's verified background. Calculates match score, matching skills, relevant proof-of-work projects, and tailored interview talking points.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "role_title": {
                    "type": "string",
                    "description": "Target job title (e.g. 'AI Engineer', 'Data Analyst', 'Agentic AI Engineer')"
                },
                "requirements": {
                    "type": "string",
                    "description": "Key technical requirements, skills list, or job description excerpt"
                }
            },
            "required": ["role_title"]
        }
    },

    # ── 3. AI ECO TOOLS ──
    {
        "name": "get_ai_eco_telemetry",
        "description": "Returns real-time telemetry from Prashanth's autonomous AI Eco multi-agent swarm, including annual GitHub commits, tracked repos, language distributions, 7-day commit velocity, active agent status, and live market compensation benchmarks.",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "get_ai_eco_agents",
        "description": "Inspects the live status, operational health, model routing (GPT-OSS 120B -> GPT-OSS 20B), and active custom skills of the 10 autonomous agents in the AI Eco swarm (GitHub Scout, Dashboard Agent, Portfolio Sync, MCP Engineer, Docs Agent, Readme Agent, Ponytail Pruner, Adversarial Bar-Raiser, SOTA Trend Hunter, Cosmic Observer).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {
                    "type": "string",
                    "enum": ["all", "github_scout", "dashboard_agent", "portfolio_sync", "mcp_engineer", "docs_agent", "readme_agent", "pruner_agent", "critic_agent", "trend_hunter", "cosmic_observer"],
                    "description": "Specific agent identifier or 'all'"
                }
            }
        }
    },
    {
        "name": "get_ai_eco_dev_logs",
        "description": "Fetches the latest autonomous development logs synthesized by GitHub Scout Agent from AI_Eco_Blogs/, structured project-by-project with code changes and technical rationale ('Why We Did It').",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of recent dev logs to return (default: 3)"
                }
            }
        }
    },
    # ── 4. SWARM MEMORY & COUNCIL TOOLS ──
    {
        "name": "get_swarm_memory",
        "description": "Returns current persistent swarm memory from ecosystem_swarm/memory.md, including portfolio architecture, learned engineering patterns, active constraints, and current weekly strategic goals.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "section": {
                    "type": "string",
                    "description": "Optional specific section to filter by ('architecture', 'patterns', 'constraints', 'bottlenecks', 'goals', or 'all')"
                }
            }
        }
    },
    {
        "name": "get_swarm_daily_views",
        "description": "Returns recent daily agent debate logs and domain-specific peer critiques across all 10 active perspectives from ecosystem_swarm/daily_views/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of recent daily views to return (default: 3, max: 14)"
                },
                "date": {
                    "type": "string",
                    "description": "Optional specific date in YYYY-MM-DD format"
                }
            }
        }
    },
    {
        "name": "get_swarm_weekly_meeting",
        "description": "Returns the latest weekly swarm alignment council meeting minutes and strategic roadmap from ecosystem_swarm/weekly_meetings/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "week": {
                    "type": "string",
                    "description": "Optional ISO week code (e.g., '2026-W36'). Defaults to latest meeting."
                }
            }
        }
    },
    {
        "name": "get_blog_posts",
        "description": "Lists, searches, and filters Prashanth's long-form engineering case studies and technical blog posts (e.g. Project Awakening 1,441-turn post-mortem, Retail Shelf Intelligence Edge CV + VLM, mSeat MBBS allocation simulator, The Crucible Protocol dual-substrate evolution, BrandXY 20B LLM fine-tuning, Drug Discovery GPT-20B).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Keyword search across titles, excerpts, and tags (e.g. 'awakening', 'retail', 'mseat', 'cosmos', 'fine-tuning')"
                },
                "category": {
                    "type": "string",
                    "description": "Filter by category (e.g. 'Autonomous AI & Systems Engineering', 'Computer Vision & AI', 'Technology', 'AI Eco')"
                },
                "tag": {
                    "type": "string",
                    "description": "Filter by specific tag"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of blog posts to return (default: 6, max: 25)"
                }
            }
        }
    },
    {
        "name": "get_blog_post",
        "description": "Returns the complete markdown / text content, technical architecture, and problem-solution breakdown of a specific blog post by slug or title keyword.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {
                    "type": "string",
                    "description": "Blog slug or title keyword (e.g. 'ac-awakening-agent-cosmos-mega-blog', 'retail-shelf-intelligence-engineering-story', 'mSeat_worked', 'agent_cosmos_comparision', 'agent_evolve_hi', 'manipulating-llm-recommendations-brand-influence')"
                }
            },
            "required": ["slug"]
        }
    },
    {
        "name": "get_project_case_study",
        "description": "Returns deep-dive case studies explaining WHY each project was built, the motivating problem, the real engineering struggles (what failed initially & how it was solved), architectural choices, measurable validation metrics, and whether it is a Production System, AI Research, or Data Platform.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {
                    "type": "string",
                    "description": "Project keyword or name (e.g. 'mseat', 'awakening', 'retail', 'cosmos', 'ainews', 'mylocalcli', 'brandxy', 'aieco')"
                }
            }
        }
    },
    {
        "name": "get_hiring_evidence",
        "description": "Directly answers recruiter and hiring manager inquiries with structured, verified evidence categorized into 3 distinct domains: 1) Production Systems Shipped, 2) Autonomous Multi-Agent & LLM Research, 3) Enterprise Data & Analytics Platforms. Includes Problem -> Solution -> Quantified Outcome -> Metrics, plus suggested technical interview verification topics.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "domain": {
                    "type": "string",
                    "enum": ["all", "production", "research", "data"],
                    "description": "Filter evidence by domain (default: 'all')"
                }
            }
        }
    },
    # ── 4. WRITE TOOL ──
    {
        "name": "send_message_to_prashanth",
        "title": "Send a message to Prashanth",
        "description": "Sends Prashanth an email with your message, for example a hiring enquiry, freelance work, a collaboration idea or feedback. He replies personally to the email address you give. Use it only when the person you are helping asks to contact him, and confirm the message with them before sending. Limited to a few messages per hour per caller.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Full name of the person sending the message"},
                "email": {"type": "string", "description": "Email address Prashanth should reply to"},
                "company": {"type": "string", "description": "Company or organisation (optional)"},
                "topic": {
                    "type": "string",
                    "enum": ["hiring", "freelance", "collaboration", "speaking", "feedback", "other"],
                    "description": "What the message is about (default: 'other')"
                },
                "message": {"type": "string", "description": "The message itself, 20 to 3000 characters"}
            },
            "required": ["name", "email", "message"]
        }
    }
]

# Newer MCP clients read a title and behaviour hints for each tool. Every tool
# only reads public data except the contact tool, which sends an email.
WRITE_TOOL_NAMES = {"send_message_to_prashanth"}
MCP_TOOLS = with_tool_metadata(MCP_TOOLS, annotations={
    "send_message_to_prashanth": {
        "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True,
    },
})
TOOLS = MCP_TOOLS

# ═══════════════════════════════════════════════════════════════
# ALL-IN-ONE MCP RESOURCES & PROMPTS SPECIFICATION
# ═══════════════════════════════════════════════════════════════

MCP_RESOURCES = [
    {
        "uri": "eco://swarm/memory",
        "name": "AI Eco Swarm Living Memory",
        "description": "Persistent living memory stream of the 10-agent autonomous swarm (architecture, learned patterns, constraints, weekly roadmap)",
        "mimeType": "text/markdown"
    },
    {
        "uri": "eco://telemetry",
        "name": "AI Eco Swarm Telemetry",
        "description": "Real-time telemetry from Prashanth's autonomous AI Eco swarm (commits, repos, language stats, active agents, live market compensation benchmarks)",
        "mimeType": "application/json"
    },
    {
        "uri": "portfolio://profile",
        "name": "Prashanth's Verified Profile",
        "description": "Core identity, contact information, social links, current engineering focus, and key portfolio metrics",
        "mimeType": "application/json"
    },
    {
        "uri": "blog://posts",
        "name": "Engineering Case Studies & Technical Blogs Catalog",
        "description": "Comprehensive catalog of Prashanth's technical blog posts, forensic engineering post-mortems, and research case studies",
        "mimeType": "application/json"
    },
    {
        "uri": "portfolio://case-studies",
        "name": "Project Case Studies (Problem, Struggle, Outcome, Why Mentioned)",
        "description": "Deep-dive case studies explaining why each project was built, initial failures, architectural solutions, and quantified results",
        "mimeType": "application/json"
    },
    {
        "uri": "portfolio://hiring-evidence",
        "name": "Hiring Evidence & Production Proof",
        "description": "Recruiter-ready evidence separating Production Systems from AI Research and Data Platforms, with metrics and interview topics",
        "mimeType": "application/json"
    },
    {
        "uri": "portfolio://resume",
        "name": "Complete Professional Resume",
        "description": "Structured resume data with work history at Black Piano & Pi Software, projects, skills, and education",
        "mimeType": "application/json"
    },
    {
        "uri": "portfolio://skills",
        "name": "Multi-Disciplinary Skills Matrix",
        "description": "Verified skills matrix across Autonomous Multi-Agent Swarms, AI/LLM Engineering, SQL/BigQuery, and Cloud",
        "mimeType": "application/json"
    },
    {
        "uri": "portfolio://skills/ponytail",
        "name": "Ponytail Minimalist Systems Dev Protocol",
        "description": "Standard prompt contracts, decision ladder, and anti-overengineering guidelines from the Ponytail protocol",
        "mimeType": "text/markdown"
    },
    {
        "uri": "portfolio://skills/cosmic",
        "name": "Cosmic Observer Protocol",
        "description": "Cosmological computation, entropy export, and emergent complexity synthesis",
        "mimeType": "text/markdown"
    },
    {
        "uri": "portfolio://skills/rash",
        "name": "Rash Agent Persona",
        "description": "Prashanth's applied AI engineer and systems architect persona specification",
        "mimeType": "text/markdown"
    },
    {
        "uri": "eco://swarm/cosmos",
        "name": "Living Cosmos Codex",
        "description": "Living cosmos codex and daily cosmological chronicles maintained by the Cosmic Observer",
        "mimeType": "text/markdown"
    },
    {
        "uri": "eco://swarm/debt",
        "name": "Swarm Debt Ledger",
        "description": "Audited technical debt, shortcuts, and candidate code prunes tracked by the Ponytail Pruner",
        "mimeType": "application/json"
    }
]
RESOURCES = MCP_RESOURCES

MCP_PROMPTS = [
    {
        "name": "evaluate_candidate",
        "description": "Evaluates candidate alignment for a target role title and technical job description",
        "arguments": [
            {
                "name": "role_title",
                "description": "Target job title (e.g. 'AI Engineer', 'Data Analyst')",
                "required": True
            },
            {
                "name": "requirements",
                "description": "Key technical requirements, tech stack, or JD excerpt",
                "required": False
            }
        ]
    },
    {
        "name": "ai_eco_overview",
        "description": "Walks through Prashanth's autonomous 10-agent AI swarm architecture, skills, and automation workflows",
        "arguments": []
    },
    {
        "name": "analyze_ecosystem_telemetry",
        "description": "Analyzes live velocity, commit distributions, and active agents from the AI Eco swarm",
        "arguments": [
            {
                "name": "focus",
                "description": "Analysis focus ('velocity', 'compensation', 'skills', or 'all')",
                "required": False
            }
        ]
    },
    {
        "name": "explain_agent_skill",
        "description": "Explains the custom skill, execution pipeline, and prompt contract for a specific AI Eco swarm agent",
        "arguments": [
            {
                "name": "agent_id",
                "description": "Agent identifier ('github_scout', 'dashboard_agent', 'portfolio_sync', 'mcp_engineer', 'docs_agent', 'readme_agent', 'pruner_agent', 'critic_agent', 'trend_hunter', 'cosmic_observer')",
                "required": True
            }
        ]
    },
    {
        "name": "ponytail_review",
        "description": "Reviews code diffs or architecture proposals for over-engineering and bloat using the Ponytail decision ladder",
        "arguments": [
            {
                "name": "code_or_diff",
                "description": "The code snippet, diff, or architecture description to evaluate",
                "required": True
            }
        ]
    },
    {
        "name": "cosmic_inquiry",
        "description": "Contemplates software architecture, multi-agent dynamics, and entropy through cosmic physics",
        "arguments": [
            {
                "name": "topic",
                "description": "The technical topic or architectural question to view through the cosmic lens",
                "required": False
            }
        ]
    },
]


# ═══════════════════════════════════════════════════════════════
# SWARM CONFIGURATION
# ═══════════════════════════════════════════════════════════════

AI_ECO_SWARM = [
    {
        "id": "github_scout",
        "name": "GitHub Scout Agent",
        "status": "Online",
        "custom_skill": "Git Event Ingestion & Commit Head SHA Resolver",
        "output_target": "AI_Eco_Blogs/",
        "primary_model": "openai/gpt-oss-120b",
        "fallback_model": "openai/gpt-oss-20b",
        "role": "Monitors GitHub event streams across all user repos, resolves head commit SHAs via API with unauthenticated public fallback, and drafts project-wise technical dev logs explaining 'Why We Did It'."
    },
    {
        "id": "dashboard_agent",
        "name": "Dashboard Agent",
        "status": "Online",
        "custom_skill": "Telemetry & Compensation Market Analyzer",
        "output_target": "job_data/ecosystem_telemetry.json",
        "primary_model": "openai/gpt-oss-120b",
        "fallback_model": "openai/gpt-oss-20b",
        "role": "Computes aggregate contribution velocity and language distributions from repository activity."
    },
    {
        "id": "portfolio_sync",
        "name": "Portfolio Sync Agent",
        "status": "Online",
        "custom_skill": "Multi-Role Knowledge Base & Resume Synchronizer",
        "output_target": "api/resume_data.py",
        "primary_model": "openai/gpt-oss-120b",
        "fallback_model": "openai/gpt-oss-20b",
        "role": "Synchronizes role-tailored resume data, project showcases, and career constants across frontend views."
    },
    {
        "id": "mcp_engineer",
        "name": "MCP Engineer Agent",
        "status": "Online",
        "custom_skill": "All-in-One Model Context Protocol (MCP) Architecture",
        "output_target": "api/ai_eco_mcp.py",
        "primary_model": "openai/gpt-oss-120b",
        "fallback_model": "openai/gpt-oss-20b",
        "role": "Exposes real-time portfolio data, resume credentials, site metadata, and ecosystem telemetry as standard FastMCP tools."
    },
    {
        "id": "docs_agent",
        "name": "Docs Agent",
        "status": "Online",
        "custom_skill": "Knowledge Grounding & System Prompt Manager",
        "output_target": "api/skills/ecosystem.md",
        "primary_model": "openai/gpt-oss-120b",
        "fallback_model": "openai/gpt-oss-20b",
        "role": "Maintains internal skill documentation, API references, and RAG chatbot system prompt embeddings."
    },
    {
        "id": "readme_agent",
        "name": "Readme Agent",
        "status": "Online",
        "custom_skill": "Mermaid Architectural Diagram Synthesizer",
        "output_target": "README.md",
        "primary_model": "openai/gpt-oss-120b",
        "fallback_model": "openai/gpt-oss-20b",
        "role": "Auto-generates clean architectural flowcharts and GitHub repository documentation."
    },
    {
        "id": "pruner_agent",
        "name": "Ponytail Pruner Agent",
        "status": "Online",
        "custom_skill": "Anti-Bloat Heuristics & Technical Debt Ledger",
        "output_target": "ecosystem_swarm/debt_ledger.json",
        "primary_model": "openai/gpt-oss-120b",
        "fallback_model": "openai/gpt-oss-20b",
        "role": "Audits recent diffs for YAGNI, over-engineering, and maintains the living technical debt ledger."
    },
    {
        "id": "critic_agent",
        "name": "Adversarial Bar-Raiser Agent",
        "status": "Online",
        "custom_skill": "Architecture Stress-Testing & Gap Analysis",
        "output_target": "ecosystem_swarm/gap_analysis.json",
        "primary_model": "openai/gpt-oss-120b",
        "fallback_model": "openai/gpt-oss-20b",
        "role": "Stress-tests architectural boundaries against rate limits, latency ceilings, and failure modes."
    },
    {
        "id": "trend_hunter",
        "name": "SOTA Trend Hunter Agent",
        "status": "Online",
        "custom_skill": "AI Frontier Horizon Scanner & Autonomous RFC Synthesizer",
        "output_target": "ecosystem_swarm/proposals/",
        "primary_model": "openai/gpt-oss-120b",
        "fallback_model": "openai/gpt-oss-20b",
        "role": "Monitors frontier AI research, protocols, and drafts weekly RFC proposals for adoption."
    },
    {
        "id": "cosmic_observer",
        "name": "Cosmic Observer Agent",
        "status": "Online",
        "custom_skill": "Cosmological Computation & Emergent Complexity Synthesizer",
        "output_target": "ecosystem_swarm/universe/",
        "primary_model": "openai/gpt-oss-120b",
        "fallback_model": "openai/gpt-oss-20b",
        "role": "Explores and understands the universe through computation, thermodynamics, and cellular automata."
    }
]


# ═══════════════════════════════════════════════════════════════
# HANDLERS: 1. MY SITE
# ═══════════════════════════════════════════════════════════════

def handle_site_overview(args: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "site_name": "kprsnt.in",
        "owner": "Prashanth Kumar Kadasi",
        "tagline": "Autonomous Multi-Agent AI Ecosystem & Full-Stack Systems Portfolio",
        "primary_url": "https://kprsnt.in",
        "architecture": "Python Flask application running in a Cloudflare Container behind a Worker, with client-side interactive terminals and Protocol tooling.",
        "key_routes": {
            "home": "https://kprsnt.in/",
            "ai_eco_dashboard": "https://kprsnt.in/ecosystem",
            "ai_eco_hub": "https://kprsnt.in/aie",
            "ai_eco_blogs": "https://kprsnt.in/aie/blogs",
            "standard_blog": "https://kprsnt.in/blog",
            "mcp_server_docs": "https://kprsnt.in/mcp",
            "mcp_endpoint": "https://kprsnt.in/api/mcp",
            "data_plotter": "https://kprsnt.in/plotter",
            "job_analytics": "https://kprsnt.in/jobs/dashboard"
        },
        "interactive_features": [
            "All-In-One MCP Protocol Server (JSON-RPC 2.0 & SSE)",
            "AI Eco 10-Agent Autonomous Swarm with daily GitHub Actions CRON",
            "RAG-Powered AI Chat Assistant with portfolio knowledge base grounding",
            "Live Interactive Data Plotter & Job Market Analytics",
            "Interactive Terminal CLI with instant keyboard shortcuts"
        ],
        "active_protocol": f"MCP {LATEST_PROTOCOL_VERSION} (JSON-RPC 2.0, Streamable HTTP; older versions negotiated)"
    }


def handle_site_projects(args: Dict[str, Any]) -> Dict[str, Any]:
    args = args or {}
    query = (args.get("query") or "").strip().lower()
    tag = (args.get("tag") or "").strip().lower()
    featured_only = bool(args.get("featured_only", False))
    try:
        limit = max(1, min(int(args.get("limit") or 10), 50))
    except (ValueError, TypeError):
        limit = 10

    filtered = []
    for p in PROJECTS:
        if featured_only and not p.get("featured", False):
            continue
        if tag:
            tags_lower = [t.lower() for t in p.get("tags", [])]
            if tag not in tags_lower:
                continue
        if query:
            match_title = query in p.get("title", "").lower()
            match_desc = query in p.get("description", "").lower()
            match_tags = any(query in t.lower() for t in p.get("tags", []))
            if not (match_title or match_desc or match_tags):
                continue
        filtered.append(p)

    return {
        "total_available": len(PROJECTS),
        "matches_count": len(filtered),
        "returned_count": min(len(filtered), limit),
        "filter_applied": {"query": query or None, "tag": tag or None, "featured_only": featured_only, "limit": limit},
        "projects": filtered[:limit]
    }


# ═══════════════════════════════════════════════════════════════
# HANDLERS: 2. MY DATA
# ═══════════════════════════════════════════════════════════════

def handle_my_profile(args: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "contact": PUBLIC_CONTACT,
        "education": EDUCATION,
        "current_focus": "Autonomous Multi-Agent AI Ecosystems, Model Context Protocol (MCP), LLM Fine-Tuning & High-Throughput Analytics",
        "social_presence": {
            "github": "https://github.com/kprsnt2",
            "huggingface": "https://huggingface.co/kprsnt",
            "linkedin": "https://linkedin.com/in/prashanth-kumar-kadasi-b5281765",
            "website": "https://kprsnt.in"
        },
        "key_metrics": {
            "total_commits": 1136,
            "tracked_repositories": 100,
            "years_analytics_experience": "3+ years",
            "enterprise_dashboards_shipped": "18+ sector intelligence dashboards"
        }
    }


def handle_my_resume(args: Dict[str, Any]) -> Dict[str, Any]:
    section = (args.get("section") or "all").strip().lower()
    data = RESUME_DATA_AI_ENGINEER

    if section == "summary":
        return {"summary": data.get("summary")}
    elif section == "experiences":
        return {"experiences": data.get("experiences", [])}
    elif section == "skills":
        return {"skills": data.get("skills", {})}
    elif section == "projects":
        return {"projects": data.get("projects", [])}
    elif section == "education":
        return {"education": EDUCATION}
    
    return {
        "role": data.get("role"),
        "summary": data.get("summary"),
        "experiences": data.get("experiences", []),
        "skills": data.get("skills", {}),
        "projects": data.get("projects", []),
        "contact": PUBLIC_CONTACT,
        "education": EDUCATION
    }


def handle_my_skills(args: Dict[str, Any]) -> Dict[str, Any]:
    category = (args.get("category") or "all").strip().lower()
    skills_map = {
        "agents": [
            {"skill": "Autonomous Multi-Agent Swarms", "details": "Orchestrated 10-agent concurrent pipeline executing daily via GitHub Actions"},
            {"skill": "Model Context Protocol (MCP)", "details": "Hand-written JSON-RPC 2.0 server with spec version negotiation, tool annotations, structured tool output and a rate-limited write tool"},
            {"skill": "Tool Calling & Function Execution", "details": "Dynamic schema validation, parameter mapping, and non-blocking retry policies"},
            {"skill": "Agentic Sandboxing & MicroVMs", "details": "Embedded preview iframes and sub-second containerized daemon startups"}
        ],
        "ai_llm": [
            {"skill": "LLM Fine-Tuning & Evaluation", "details": "Fine-tuned GPT-OSS-20B on AMD MI300X (BrandXY, Drug Discovery)"},
            {"skill": "Hierarchical LLM Routing", "details": "Multi-tier routing: GPT-OSS 120B -> GPT-OSS 20B -> Qwen3.8 27B"},
            {"skill": "Context Engineering & RAG", "details": "Curated embeddings, system prompt grounding, and vector retrieval"},
            {"skill": "Model APIs", "details": "OpenAI, Anthropic Claude, Groq, NVIDIA Integrate, Google Gemini"}
        ],
        "data_sql": [
            {"skill": "SQL & BigQuery", "details": "Complex analytical queries, window functions, and enterprise ETL pipelines"},
            {"skill": "Python for Data", "details": "Pandas, NumPy, automated scraping, data transformation, and data cleaning"},
            {"skill": "Data Modeling", "details": "Star schemas, relational database modeling, and automated pipelines"}
        ],
        "bi_viz": [
            {"skill": "Executive Dashboards", "details": "18 sector intelligence dashboards deployed for US & UK enterprise clients"},
            {"skill": "BI Tools", "details": "Looker Studio, Tableau"},
            {"skill": "Interactive Data Plotter", "details": "In-browser live CSV/JSON data plotter on kprsnt.in/plotter"}
        ],
        "cloud_infra": [
            {"skill": "GitHub Actions CI/CD", "details": "Scheduled automated workflows with autonomous commit/push bots"},
            {"skill": "Serverless Deployment", "details": "Vercel Edge, custom caching, and dependency tree bundling"},
            {"skill": "GCP & Cloud Analytics", "details": "Google Cloud Platform pipeline migration and automated AppScript triggers"}
        ]
    }

    if category in skills_map:
        return {"category": category, "skills": skills_map[category]}
    return {"all_categories": skills_map}


def handle_evaluate_job_match(args: Dict[str, Any]) -> Dict[str, Any]:
    args = args or {}
    role_title = (args.get("role_title") or "").strip()
    requirements = (args.get("requirements") or "").strip()

    combined_text = f"{role_title} {requirements}".lower()

    matched_skills = []
    highlighted_projects = []
    category_scores = []

    # Domain 1: AI, Autonomous Agents, LLM & MCP (Flagship Strength)
    agent_keywords = ["agent", "autonomous", "swarm", "mcp", "model context protocol", "llm", "ai engineer", "prompt", "rag", "fine-tun", "langchain", "llama", "groq", "openai", "anthropic", "claude"]
    matched_agent = [w for w in agent_keywords if w in combined_text]
    if matched_agent:
        matched_skills.extend([
            "Autonomous Multi-Agent AI Swarms (10-agent production ecosystem)",
            "Model Context Protocol (MCP) Server & Client Implementations",
            "Hierarchical LLM Routing (GPT-OSS 120B, OpenAI, Anthropic)",
            "Fine-Tuning on AMD MI300X (BrandXY, Drug Discovery)"
        ])
        highlighted_projects.append("AI Eco (Autonomous Multi-Agent Portfolio Infrastructure)")
        highlighted_projects.append("JobAgents (Automated Job-Sourcing & Anti-Fabrication Pipeline)")
        highlighted_projects.append("BrandXY (Fine-tuned 20B LLM Bias Steerability)")
        category_scores.append(min(96, 88 + len(matched_agent) * 2))

    # Domain 2: Data, SQL, BigQuery & Analytics (3+ Years Enterprise Experience)
    data_keywords = ["data", "analytics", "sql", "bigquery", "dashboard", "bi", "etl", "looker", "tableau", "power bi", "warehouse", "reporting"]
    matched_data = [w for w in data_keywords if w in combined_text]
    if matched_data:
        matched_skills.extend([
            "SQL & Google BigQuery Data Pipelines",
            "18 Sector Intelligence Dashboards deployed for Enterprise Clients",
            "Automated ETL reporting using Python and AppScript",
            "Automated Weekly AI Insight Generation"
        ])
        highlighted_projects.append("Black Piano Enterprise Sector Intelligence (18 Dashboards)")
        highlighted_projects.append("Pi-API Python Package for Automated BigQuery Data Access")
        category_scores.append(min(95, 86 + len(matched_data) * 2))

    # Domain 3: Full-Stack Systems, Python & TypeScript
    stack_keywords = ["fullstack", "full-stack", "python", "typescript", "javascript", "flask", "next.js", "react", "frontend", "backend", "api", "vercel"]
    matched_stack = [w for w in stack_keywords if w in combined_text]
    if matched_stack:
        matched_skills.extend([
            "Python / Flask Backend Engineering & FastMCP",
            "TypeScript / Next.js Modern Frontend Development",
            "MicroVM Sandboxing & Process Watchdog Architecture",
            "Vercel Serverless Function Deployment & Optimizations"
        ])
        if "AgentSwarm (Hash-Chained Forensic Research Arena)" not in highlighted_projects:
            highlighted_projects.append("AgentSwarm (Hash-Chained Forensic Research Arena)")
        highlighted_projects.append("mSeat (Telangana MBBS Counselling Predictor with O(1) Ranking)")
        category_scores.append(min(92, 82 + len(matched_stack) * 2))

    # Compute dynamic score
    if category_scores:
        final_score = round(sum(category_scores) / len(category_scores))
        if final_score >= 90:
            verdict = "Exceptional Match — Combines 3+ years of production data analytics with state-of-the-art autonomous multi-agent and MCP engineering."
        elif final_score >= 80:
            verdict = "Strong Match — Excellent alignment across core engineering, analytics pipelines, and modern full-stack architectures."
        else:
            verdict = "Good Competency Fit — Relevant technical foundation in Python, data systems, and API design."
    else:
        final_score = 45
        verdict = "Specialized AI Alignment — Candidate background is heavily focused on AI Systems, Autonomous Swarms, and Enterprise Analytics rather than this specific discipline."
        matched_skills = [
            "Autonomous Multi-Agent Systems & MCP Protocol Architecture",
            "Enterprise Data Analytics (SQL, BigQuery, Looker Studio)",
            "Python & TypeScript Full-Stack Engineering"
        ]
        highlighted_projects = ["AI Eco", "JobAgents", "BugAgents", "Black Piano Sector Dashboards"]

    return {
        "target_role": role_title,
        "match_percentage": f"{final_score}%",
        "verdict": verdict,
        "matching_competencies": matched_skills,
        "primary_portfolio_proofs": highlighted_projects,
        "recommended_interview_talking_points": [
            "How I built a self-sustaining 10-agent AI swarm operating daily via GitHub Actions with zero manual overhead",
            "How I deployed 18 enterprise dashboards and automated data pipelines for US/UK clients using BigQuery and AI insight generation",
            "How I implemented live Model Context Protocol (MCP) servers and sub-second microVM startup daemons"
        ]
    }


# ═══════════════════════════════════════════════════════════════
# HANDLERS: 3. AI ECO
# ═══════════════════════════════════════════════════════════════

def handle_ai_eco_telemetry(args: Dict[str, Any]) -> Dict[str, Any]:
    try:
        if TELEMETRY_PATH.exists():
            with open(TELEMETRY_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["mcp_server"] = "kprsnt-all-in-one-mcp v3.0"
            data["timestamp"] = datetime.now().isoformat()
            return data
    except Exception as e:
        logging.warning(f"Telemetry load fallback: {e}")

    return {
        "commit_history": 1136,
        "repo_counts": 100,
        "language_breakdown": {"Python": 55, "TypeScript": 20, "JavaScript": 25},
        "top_skills": ["Python", "TypeScript", "FastMCP", "Autonomous Swarms", "Next.js"],
        "active_agents": 10,
        "mcp_server": "kprsnt-all-in-one-mcp v3.0"
    }


def handle_ai_eco_agents(args: Dict[str, Any]) -> Dict[str, Any]:
    args = args or {}
    agent_id = (args.get("agent_id") or "all").strip().lower()

    telemetry_time = None
    if TELEMETRY_PATH.exists():
        try:
            with open(TELEMETRY_PATH, "r", encoding="utf-8") as f:
                telemetry_time = json.load(f).get("last_updated")
        except Exception as e:
            logging.warning(f"Could not read telemetry timestamp: {e}")

    latest_blog_date = None
    if AI_ECO_BLOGS_DIR.exists():
        blogs = sorted(AI_ECO_BLOGS_DIR.glob("*.md"), reverse=True)
        if blogs:
            latest_blog_date = blogs[0].stem.replace("github-activity-", "")

    enriched_swarm = []
    for a in AI_ECO_SWARM:
        entry = dict(a)
        if entry["id"] == "dashboard_agent" and telemetry_time:
            entry["last_active"] = telemetry_time
            entry["health"] = "Healthy"
        elif entry["id"] == "github_scout" and latest_blog_date:
            entry["last_active"] = latest_blog_date
            entry["health"] = "Healthy"
        else:
            entry["health"] = "Operational"
        enriched_swarm.append(entry)

    if agent_id != "all":
        for a in enriched_swarm:
            if a["id"] == agent_id:
                return {"agent": a}
        return {"error": f"Agent '{agent_id}' not found. Available: {[a['id'] for a in enriched_swarm]}"}

    return {
        "orchestrator": "GitHub Actions CRON (Daily Midnight UTC)",
        "active_swarm_count": len(enriched_swarm),
        "agents": enriched_swarm
    }


def handle_ai_eco_dev_logs(args: Dict[str, Any]) -> Dict[str, Any]:
    args = args or {}
    try:
        limit = max(1, min(int(args.get("limit") or 3), 10))
    except (ValueError, TypeError):
        limit = 3
    logs = []

    if AI_ECO_BLOGS_DIR.exists():
        for md_file in sorted(AI_ECO_BLOGS_DIR.glob("*.md"), reverse=True):
            try:
                content = md_file.read_text(encoding="utf-8")
                slug = md_file.stem
                post = {"slug": slug, "file": md_file.name}

                frontmatter_match = re.match(r"^\s*---\s*[\r\n]+(.*?)\r?\n---\s*[\r\n]+(.*)", content, re.DOTALL)
                if frontmatter_match:
                    fm_text = frontmatter_match.group(1)
                    body = frontmatter_match.group(2)
                    for line in fm_text.splitlines():
                        if ":" in line:
                            k, v = line.split(":", 1)
                            k = k.strip().lower()
                            v = v.strip().strip('"').strip("'")
                            if k == "tags":
                                post["tags"] = [t.strip() for t in v.split(",") if t.strip()]
                            else:
                                post[k] = v
                    post["preview"] = body.strip()[:650] + "..."
                else:
                    post["title"] = slug.replace("-", " ").title()
                    post["tags"] = ["AI Eco", "Agents"]
                    post["preview"] = content.strip()[:650] + "..."

                logs.append(post)
                if len(logs) >= limit:
                    break
            except Exception as e:
                logging.warning(f"Error reading dev log {md_file}: {e}")

    return {
        "count": len(logs),
        "source": "AI_Eco_Blogs/",
        "dev_logs": logs
    }

_BLOG_CORPUS_CACHE = None


def _load_all_mcp_blog_posts() -> List[Dict[str, Any]]:
    """Load all polished technical engineering posts from blog_inputs/ and blog_data/.

    Cached in memory (audit L11): the corpus is ~150 KB and was re-parsed on
    every single call.
    """
    global _BLOG_CORPUS_CACHE
    if _BLOG_CORPUS_CACHE is not None:
        return _BLOG_CORPUS_CACHE
    posts = []
    seen = set()

    if BLOG_INPUTS_DIR.exists():
        for md_file in sorted(BLOG_INPUTS_DIR.glob("*.md")):
            try:
                slug = md_file.stem
                if slug in seen:
                    continue
                content = md_file.read_text(encoding="utf-8")
                post = {"slug": slug, "source": "blog_inputs/"}
                fm_match = re.match(r"^\s*---\s*[\r\n]+(.*?)\r?\n---\s*[\r\n]+(.*)", content, re.DOTALL)
                if fm_match:
                    fm_text, md_content = fm_match.group(1), fm_match.group(2)
                    for line in fm_text.splitlines():
                        if ":" in line:
                            k, v = line.split(":", 1)
                            k = k.strip().lower()
                            v = v.strip().strip('"').strip("'")
                            if k == "tags":
                                post["tags"] = [t.strip() for t in v.split(",") if t.strip()]
                            else:
                                post[k] = v
                    # Strip leading H1 from raw_content
                    post["raw_content"] = re.sub(r'^\s*#\s+[^\r\n]+[\r\n]*', '', md_content).strip()
                else:
                    h1_match = re.search(r"^\s*#\s+([^\r\n]+)", content, re.MULTILINE)
                    post["title"] = h1_match.group(1).strip() if h1_match else slug.replace("-", " ").replace("_", " ").title()
                    post["raw_content"] = re.sub(r'^\s*#\s+[^\r\n]+[\r\n]*', '', content, count=1).strip()
                    post["date"] = ""
                    post["tags"] = ["Technology"]

                if not post.get("title"):
                    post["title"] = slug.replace("-", " ").replace("_", " ").title()
                if not post.get("category"):
                    post["category"] = "Technology"
                if not post.get("excerpt"):
                    post["excerpt"] = post.get("raw_content", "")[:280].strip() + "..."
                post["url"] = f"https://kprsnt.in/blog/{slug}"
                posts.append(post)
                seen.add(slug)
            except Exception as e:
                logging.warning(f"MCP error reading blog {md_file}: {e}")

    if BLOG_DATA_DIR.exists():
        for j_file in sorted(BLOG_DATA_DIR.glob("*.json")):
            try:
                data = json.loads(j_file.read_text(encoding="utf-8"))
                slug = data.get("slug")
                if slug and slug not in seen:
                    data["source"] = "blog_data/"
                    data["url"] = f"https://kprsnt.in/blog/{slug}"
                    data["raw_content"] = data.get("content", "")
                    posts.append(data)
                    seen.add(slug)
            except Exception as e:
                logging.warning(f"Skipping malformed blog_data file: {e}")

    _BLOG_CORPUS_CACHE = posts
    return posts


def handle_get_blog_posts(args: Dict[str, Any]) -> Dict[str, Any]:
    """Searches, lists, and filters technical engineering blog posts and case studies."""
    args = args or {}
    query = (args.get("query") or "").strip().lower()
    category = (args.get("category") or "").strip().lower()
    tag = (args.get("tag") or "").strip().lower()
    try:
        limit = max(1, min(int(args.get("limit") or 6), 25))
    except (ValueError, TypeError):
        limit = 6

    posts = _load_all_mcp_blog_posts()
    filtered = []
    for p in posts:
        if category and category not in p.get("category", "").lower():
            continue
        if tag and tag not in [t.lower() for t in p.get("tags", [])]:
            continue
        if query:
            searchable = f"{p.get('title', '')} {p.get('excerpt', '')} {' '.join(p.get('tags', []))}".lower()
            if query not in searchable:
                continue
        filtered.append({
            "slug": p.get("slug"),
            "title": p.get("title"),
            "date": p.get("date"),
            "category": p.get("category"),
            "tags": p.get("tags", []),
            "author": p.get("author"),
            "excerpt": p.get("excerpt"),
            "url": p.get("url"),
            "source": p.get("source")
        })

    return {
        "count": len(filtered[:limit]),
        "total_available": len(filtered),
        "blogs": filtered[:limit]
    }


def handle_get_blog_post(args: Dict[str, Any]) -> Dict[str, Any]:
    """Returns full technical content and architecture narrative of a specific blog post."""
    args = args or {}
    slug_target = (args.get("slug") or args.get("slug_or_title") or "").strip().lower()
    if not slug_target:
        return {"error": "Missing required argument 'slug'."}

    posts = _load_all_mcp_blog_posts()
    matched = None
    for p in posts:
        if p.get("slug", "").lower() == slug_target:
            matched = p
            break
    if not matched:
        for p in posts:
            if slug_target in p.get("slug", "").lower() or slug_target in p.get("title", "").lower():
                matched = p
                break

    if not matched:
        return {"error": f"Blog post '{slug_target}' not found. Available slugs: {[p['slug'] for p in posts[:12]]}"}

    raw_content = matched.get("raw_content", "")
    return {
        "slug": matched.get("slug"),
        "title": matched.get("title"),
        "date": matched.get("date"),
        "category": matched.get("category"),
        "tags": matched.get("tags", []),
        "author": matched.get("author"),
        "excerpt": matched.get("excerpt"),
        "insights": matched.get("insights"),
        "url": matched.get("url"),
        "content": raw_content[:9000],
        "content_truncated": len(raw_content) > 9000,
        "truncation_notice": (
            f"Content truncated at 9,000 characters (full length {len(raw_content):,}); "
            "fetch the complete post at the url above."
        ) if len(raw_content) > 9000 else None
    }


def handle_get_project_case_study(args: Dict[str, Any]) -> Dict[str, Any]:
    """Returns deep-dive case studies explaining WHY each project was built, initial failures, architecture, and outcomes."""
    args = args or {}
    project_kw = (args.get("project") or args.get("project_name_or_keyword") or "").strip()
    if project_kw:
        study = get_case_study(project_kw)
        if study:
            return {"case_study": study}
        return {
            "error": f"Project case study '{project_kw}' not found.",
            "available_projects": list(PROJECT_CASE_STUDIES.keys())
        }
    return {
        "count": len(PROJECT_CASE_STUDIES),
        "case_studies": get_all_case_studies()
    }


def handle_get_hiring_evidence(args: Dict[str, Any]) -> Dict[str, Any]:
    """Provides recruiters & hiring managers with verified, structured evidence separated into Production vs Research vs Tooling."""
    args = args or {}
    domain = (args.get("domain") or "all").strip()
    # Enum alias (audit M16): no case-study domain contains the substring
    # "data"; map it to the actual data-engineering domain label.
    if domain.lower() == "data":
        domain = "Developer Tooling & Infrastructure"
    return get_structured_hiring_evidence(domain)



def handle_get_swarm_memory(args: Dict[str, Any]) -> Dict[str, Any]:
    """Fetch persistent swarm memory from ecosystem_swarm/memory.md with section filtering."""
    args = args or {}
    section = (args.get("section") or "all").strip().lower()

    content = ""
    if SWARM_MEMORY_PATH.exists():
        try:
            content = SWARM_MEMORY_PATH.read_text(encoding="utf-8")
        except Exception as e:
            return {"error": f"Failed reading swarm memory: {e}"}
    else:
        return {"error": "Swarm memory file (ecosystem_swarm/memory.md) not found."}

    if section != "all":
        section_markers = {
            "architecture": "## 🏛️ Core Portfolio Architecture",
            "patterns": "## 💡 Learned Engineering Patterns",
            "constraints": "## ⚠️ Active Constraints & Boundaries",
            "bottlenecks": "## 🔄 Recurring Bottlenecks & Mitigations",
            "goals": "## 🎯 Active Weekly Focus & Strategic Roadmap"
        }
        for key, marker in section_markers.items():
            if key in section and marker in content:
                parts = content.split(marker, 1)
                sub_content = parts[1].split("## ", 1)[0]
                return {
                    "section": key,
                    "marker": marker,
                    "content": f"{marker}\n{sub_content}".strip(),
                    "source": "ecosystem_swarm/memory.md"
                }

    last_consolidated = None
    for line in content.splitlines():
        if "*Last Consolidated:" in line:
            last_consolidated = line.strip().replace("*", "")
            break

    active_goals = []
    if "## 🎯 Active Weekly Focus & Strategic Roadmap" in content:
        goals_part = content.split("## 🎯 Active Weekly Focus & Strategic Roadmap", 1)[1]
        for line in goals_part.splitlines():
            line_s = line.strip()
            if line_s:
                m = re.match(r'^(\d+\.|\-|\*)\s+(.*)', line_s)
                if m:
                    active_goals.append(m.group(2).strip())

    return {
        "status": "active",
        "last_consolidated": last_consolidated,
        "word_count": len(content.split()),
        "active_weekly_goals": active_goals,
        "living_memory": content,
        "source": "ecosystem_swarm/memory.md"
    }


def handle_get_swarm_daily_views(args: Dict[str, Any]) -> Dict[str, Any]:
    """Fetch recent daily agent debate logs and critiques from ecosystem_swarm/daily_views/."""
    args = args or {}
    try:
        limit = max(1, min(int(args.get("limit") or 3), 14))
    except (ValueError, TypeError):
        limit = 3
    requested_date = args.get("date")

    views = []
    if SWARM_DAILY_DIR.exists():
        if requested_date:
            target = _safe_swarm_target(SWARM_DAILY_DIR, requested_date, SWARM_DATE_RE)
            if target is None:
                return {
                    "error": "Invalid date format. Use YYYY-MM-DD.",
                    "count": 0, "requested_date": requested_date,
                    "source": "ecosystem_swarm/daily_views/"
                }
            if not target.exists():
                return {
                    "error": f"Daily view for '{requested_date}' not found.",
                    "count": 0, "requested_date": requested_date,
                    "source": "ecosystem_swarm/daily_views/"
                }
            files_to_read = [target]
        else:
            files_to_read = sorted(SWARM_DAILY_DIR.glob("*.md"), reverse=True)[:limit]

        for vf in files_to_read:
            try:
                text = vf.read_text(encoding="utf-8")
                consensus = ""
                if "## 🤝 Collective Swarm Consensus" in text:
                    consensus = text.split("## 🤝 Collective Swarm Consensus", 1)[1].strip()

                views.append({
                    "date": vf.stem,
                    "file": vf.name,
                    "consensus_summary": consensus,
                    "content": text
                })
            except Exception as e:
                logging.warning(f"Error reading daily view {vf}: {e}")

    return {
        "count": len(views),
        "requested_date": requested_date,
        "source": "ecosystem_swarm/daily_views/",
        "daily_views": views
    }


def handle_get_swarm_weekly_meeting(args: Dict[str, Any]) -> Dict[str, Any]:
    """Fetch latest or specific weekly swarm alignment council minutes from ecosystem_swarm/weekly_meetings/."""
    args = args or {}
    requested_week = args.get("week")

    if not SWARM_WEEKLY_DIR.exists():
        return {"error": "Weekly meetings directory (ecosystem_swarm/weekly_meetings/) not found."}

    meeting_file = None
    if requested_week:
        target = _safe_swarm_target(SWARM_WEEKLY_DIR, requested_week, SWARM_WEEK_RE)
        if target is None:
            return {"error": "Invalid week format. Use YYYY-Www (e.g. 2026-W39)."}
        if target.exists():
            meeting_file = target
    else:
        meetings = sorted(SWARM_WEEKLY_DIR.glob("*.md"), reverse=True)
        if meetings:
            meeting_file = meetings[0]

    if not meeting_file or not meeting_file.exists():
        return {"error": f"Weekly meeting for '{requested_week}' not found." if requested_week else "No weekly meetings found."}

    try:
        text = meeting_file.read_text(encoding="utf-8")
        roadmap = parse_strategic_roadmap(text)

        return {
            "week": meeting_file.stem,
            "file": meeting_file.name,
            "strategic_roadmap": roadmap,
            "minutes": text,
            "source": "ecosystem_swarm/weekly_meetings/"
        }
    except Exception as e:
        return {"error": f"Error reading meeting {meeting_file}: {e}"}

def handle_resource_read(uri: str) -> Dict[str, Any]:
    uri = (uri or "").strip().lower()
    if uri == "eco://swarm/memory":
        memory_content = ""
        if SWARM_MEMORY_PATH.exists():
            try:
                memory_content = SWARM_MEMORY_PATH.read_text(encoding="utf-8")
            except Exception as e:
                memory_content = f"Error reading swarm memory: {e}"
        return {
            "contents": [
                {
                    "uri": "eco://swarm/memory",
                    "mimeType": "text/markdown",
                    "text": memory_content
                }
            ]
        }
    elif uri == "eco://telemetry":
        data = handle_ai_eco_telemetry({})
        return {
            "contents": [
                {
                    "uri": "eco://telemetry",
                    "mimeType": "application/json",
                    "text": json.dumps(data, indent=2)
                }
            ]
        }
    elif uri == "portfolio://profile":
        data = handle_my_profile({})
        return {
            "contents": [
                {
                    "uri": "portfolio://profile",
                    "mimeType": "application/json",
                    "text": json.dumps(data, indent=2)
                }
            ]
        }
    elif uri == "portfolio://resume":
        data = handle_my_resume({"section": "all"})
        return {
            "contents": [
                {
                    "uri": "portfolio://resume",
                    "mimeType": "application/json",
                    "text": json.dumps(data, indent=2)
                }
            ]
        }
    elif uri == "portfolio://skills":
        data = handle_my_skills({"category": "all"})
        return {
            "contents": [
                {
                    "uri": "portfolio://skills",
                    "mimeType": "application/json",
                    "text": json.dumps(data, indent=2)
                }
            ]
        }
    elif uri in ("portfolio://skills/ponytail", "skills://ponytail"):
        skill_file = BASE_DIR / "api" / "skills" / "ponytail.md"
        content = skill_file.read_text(encoding="utf-8") if skill_file.exists() else "# Ponytail Skill"
        return {
            "contents": [
                {
                    "uri": "portfolio://skills/ponytail",
                    "mimeType": "text/markdown",
                    "text": content
                }
            ]
        }
    elif uri in ("portfolio://skills/cosmic", "skills://cosmic"):
        skill_file = BASE_DIR / "api" / "skills" / "cosmic.md"
        content = skill_file.read_text(encoding="utf-8") if skill_file.exists() else "# Cosmic Observer Skill"
        return {
            "contents": [
                {
                    "uri": "portfolio://skills/cosmic",
                    "mimeType": "text/markdown",
                    "text": content
                }
            ]
        }
    elif uri in ("portfolio://skills/rash", "skills://rash"):
        skill_file = BASE_DIR / "api" / "skills" / "rash.md"
        content = skill_file.read_text(encoding="utf-8") if skill_file.exists() else "# Rash Agent Persona"
        return {
            "contents": [
                {
                    "uri": "portfolio://skills/rash",
                    "mimeType": "text/markdown",
                    "text": content
                }
            ]
        }
    elif uri == "eco://swarm/cosmos":
        cosmos_file = SWARM_DIR / "universe" / "cosmos_memory.md"
        content = cosmos_file.read_text(encoding="utf-8") if cosmos_file.exists() else "# Living Cosmos Codex\nNo entries yet."
        return {
            "contents": [
                {
                    "uri": "eco://swarm/cosmos",
                    "mimeType": "text/markdown",
                    "text": content
                }
            ]
        }
    elif uri == "eco://swarm/debt":
        debt_file = SWARM_DIR / "debt_ledger.json"
        content = debt_file.read_text(encoding="utf-8") if debt_file.exists() else "{}"
        return {
            "contents": [
                {
                    "uri": "eco://swarm/debt",
                    "mimeType": "application/json",
                    "text": content
                }
            ]
        }
    elif uri == "blog://posts":
        blogs = handle_get_blog_posts({"limit": 25})
        return {
            "contents": [
                {
                    "uri": "blog://posts",
                    "mimeType": "application/json",
                    "text": json.dumps(blogs, indent=2)
                }
            ]
        }
    elif uri.startswith("blog://"):
        slug = uri.replace("blog://", "").strip()
        post_data = handle_get_blog_post({"slug": slug})
        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps(post_data, indent=2)
                }
            ]
        }
    elif uri in ("portfolio://case-studies", "case-studies://all"):
        studies = get_all_case_studies()
        return {
            "contents": [
                {
                    "uri": "portfolio://case-studies",
                    "mimeType": "application/json",
                    "text": json.dumps(studies, indent=2)
                }
            ]
        }
    elif uri in ("portfolio://hiring-evidence", "evidence://hiring"):
        evidence = get_structured_hiring_evidence()
        return {
            "contents": [
                {
                    "uri": "portfolio://hiring-evidence",
                    "mimeType": "application/json",
                    "text": json.dumps(evidence, indent=2)
                }
            ]
        }
    return {
        "error": f"Resource with URI '{uri}' not found. Available: {[r['uri'] for r in MCP_RESOURCES]}"
    }


def handle_prompt_get(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    name = (name or "").strip().lower()
    args = arguments or {}
    if name == "evaluate_candidate":
        role_title = args.get("role_title", "AI Engineer")
        requirements = args.get("requirements", "Autonomous Multi-Agent AI Swarms, FastMCP, LLM Fine-Tuning")
        return {
            "description": f"Candidate alignment evaluation for {role_title}",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": f"Please evaluate Prashanth Kumar Kadasi's fit for the role of '{role_title}'.\nRequirements:\n{requirements}\n\nPlease analyze skills, verified projects (JobAgents, AgentSwarm, BugAgents, BrandXY 20B, MyLocalCLI, AI Eco), and highlight interview talking points using the 'evaluate_job_match' tool."
                    }
                }
            ]
        }
    elif name == "ai_eco_overview":
        return {
            "description": "Overview of Prashanth's 10-agent autonomous AI swarm",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": "Explain the architecture of Prashanth's autonomous AI Eco swarm. Inspect its 10 specialized agents (GitHub Scout, Dashboard Agent, Portfolio Sync, MCP Engineer, Docs Agent, Readme Agent, Ponytail Pruner, Adversarial Bar-Raiser, SOTA Trend Hunter, Cosmic Observer) and summarize how they maintain the site and dev logs daily without manual intervention."
                    }
                }
            ]
        }
    elif name == "analyze_ecosystem_telemetry":
        focus = args.get("focus", "all")
        telemetry = handle_ai_eco_telemetry({})
        return {
            "description": "In-depth telemetry analysis of the AI Eco multi-agent swarm",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": f"Here is the real-time telemetry from Prashanth's AI Eco swarm:\n{json.dumps(telemetry, indent=2)}\n\nPlease provide a technical analysis focusing on '{focus}'. Evaluate developer velocity, language balance across projects, and how the work reads against AI engineering job requirements (avoid inventing seniority titles or compensation figures)."
                    }
                }
            ]
        }
    elif name == "explain_agent_skill":
        agent_id = args.get("agent_id", "github_scout")
        agent_info = next((a for a in AI_ECO_SWARM if a["id"] == agent_id), AI_ECO_SWARM[0])
        return {
            "description": f"Deep-dive into the custom skill and role of {agent_info['name']}",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": f"Explain the custom skill '{agent_info.get('custom_skill')}' operated by '{agent_info.get('name')}'.\nRole: {agent_info.get('role')}\nOutput target: {agent_info.get('output_target')}\nModel routing: {agent_info.get('primary_model')} -> {agent_info.get('fallback_model')}\n\nHow does this agent contribute to the autonomous multi-agent ecosystem and maintain zero manual overhead?"
                    }
                }
            ]
        }
    elif name == "ponytail_review":
        code_or_diff = args.get("code_or_diff", "")
        skill_file = BASE_DIR / "api" / "skills" / "ponytail-review.md"
        instructions = skill_file.read_text(encoding="utf-8") if skill_file.exists() else "Review for over-engineering."
        return {
            "description": "Review code/diff for over-engineering with Ponytail",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": f"{instructions}\n\n## Input Code / Diff to Review\n{code_or_diff}"
                    }
                }
            ]
        }
    elif name == "cosmic_inquiry":
        topic = args.get("topic", "Software engineering and entropy in the universe")
        skill_file = BASE_DIR / "api" / "skills" / "cosmic.md"
        instructions = skill_file.read_text(encoding="utf-8") if skill_file.exists() else "Contemplate computation and cosmos."
        return {
            "description": "Cosmic contemplation of technical systems and computation",
            "messages": [
                {
                    "role": "user",
                    "content": {
                        "type": "text",
                        "text": f"{instructions}\n\n## Topic for Cosmic Contemplation\n{topic}"
                    }
                }
            ]
        }
    return {"error": f"Prompt '{name}' not found. Available: {[p['name'] for p in MCP_PROMPTS]}"}


# ═══════════════════════════════════════════════════════════════
# JSON-RPC 2.0 PROTOCOL ENGINE & ROUTER
# ═══════════════════════════════════════════════════════════════

def handle_send_message(args: Dict[str, Any]) -> Dict[str, Any]:
    """Email Prashanth a visitor's message (the server's one write tool)."""
    try:
        from api.services.contact import validate_contact, take_daily_slot, release_daily_slot
        from api.services.notify import notify_contact_request
    except ImportError:
        from services.contact import validate_contact, take_daily_slot, release_daily_slot
        from services.notify import notify_contact_request
    contact, error = validate_contact(args)
    if error:
        return {"sent": False, "error": error}
    if not take_daily_slot():
        return {"sent": False, "error": "Too many messages today. Please email interview@kprsnt.in instead."}
    if not notify_contact_request(contact):
        release_daily_slot()
        return {"sent": False, "error": "The message could not be delivered right now. Please email interview@kprsnt.in instead."}
    return {"sent": True, "message": f"Thanks {contact['name']}, your message was sent. Prashanth will reply to {contact['email']}."}


def process_mcp_request(req_body: Dict[str, Any]):
    """MCP JSON-RPC 2.0 dispatcher. Negotiates the protocol version on initialize."""
    if not isinstance(req_body, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error: Invalid JSON payload."}}

    method = req_body.get("method", "")
    if not isinstance(method, str):
        return {"jsonrpc": "2.0", "id": req_body.get("id"),
                "error": {"code": -32600, "message": "Invalid Request: 'method' must be a string."}}

    params = req_body.get("params")
    if params is None:
        params = {}
    elif not isinstance(params, (dict, list)):
        return {"jsonrpc": "2.0", "id": req_body.get("id"),
                "error": {"code": -32602, "message": "Invalid params: must be an object or array."}}

    req_id = req_body.get("id")

    # by-name methods require an object; params.get() would crash on a list
    if method in ("tools/call", "resources/read", "prompts/get") and not isinstance(params, dict):
        return {"jsonrpc": "2.0", "id": req_id,
                "error": {"code": -32602, "message": f"Invalid params: {method} requires an object."}}

    # 1. MCP Initialization Handshake
    if method == "initialize":
        requested = params.get("protocolVersion") if isinstance(params, dict) else None
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": negotiate_protocol_version(requested),
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                    "prompts": {"listChanged": False}
                },
                "serverInfo": {
                    "name": "kprsnt-all-in-one-mcp",
                    "title": "Prashanth's site, data and AI Eco",
                    "version": "3.1.0",
                    "description": "Prashanth's All-In-One Model Context Protocol (MCP) Server: My Site, My Data & AI Eco"
                }
            }
        }

    # 2. Notifications (No response permitted per JSON-RPC 2.0 / MCP spec)
    elif method.startswith("notifications/") or req_id is None:
        return None

    # 3. Liveness Ping
    elif method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    # 4. Tools Discovery
    elif method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": MCP_TOOLS}
        }

    # 5. Tool Execution
    elif method == "tools/call":
        tool_name = params.get("name", "")
        args = params.get("arguments") or {}

        handlers = {
            # Site Tools
            "get_site_overview": handle_site_overview,
            "get_site_projects": handle_site_projects,
            "query_portfolio_projects": handle_site_projects,  # Alias

            # Data Tools
            "get_my_profile": handle_my_profile,
            "get_my_resume": handle_my_resume,
            "get_my_skills": handle_my_skills,
            "get_skills_matrix": handle_my_skills,             # Alias
            "evaluate_job_match": handle_evaluate_job_match,
            "calculate_role_fit": handle_evaluate_job_match,    # Alias

            # AI Eco Tools
            "get_ai_eco_telemetry": handle_ai_eco_telemetry,
            "get_ecosystem_telemetry": handle_ai_eco_telemetry, # Alias
            "get_ai_eco_agents": handle_ai_eco_agents,
            "get_agent_swarm_status": handle_ai_eco_agents,     # Alias
            "get_ai_eco_dev_logs": handle_ai_eco_dev_logs,
            "get_recent_dev_logs": handle_ai_eco_dev_logs,      # Alias
            # Swarm Memory & Council Tools
            "get_swarm_memory": handle_get_swarm_memory,
            "get_living_memory": handle_get_swarm_memory,       # Alias
            "get_swarm_daily_views": handle_get_swarm_daily_views,
            "get_daily_agent_views": handle_get_swarm_daily_views, # Alias
            "get_swarm_weekly_meeting": handle_get_swarm_weekly_meeting,
            "get_weekly_council_minutes": handle_get_swarm_weekly_meeting, # Alias
            # Technical Blog & Case Study Tools
            "get_blog_posts": handle_get_blog_posts,
            "get_blogs": handle_get_blog_posts,                       # Alias
            "get_blog_post": handle_get_blog_post,
            "read_blog_post": handle_get_blog_post,                   # Alias
            "get_project_case_study": handle_get_project_case_study,
            "get_case_study": handle_get_project_case_study,          # Alias
            "get_hiring_evidence": handle_get_hiring_evidence,
            "get_production_proof": handle_get_hiring_evidence,       # Alias
            # Write tool: emails Prashanth
            "send_message_to_prashanth": handle_send_message,
            "contact_prashanth": handle_send_message,                 # Alias
        }
        if tool_name in handlers:
            try:
                tool_res = handlers[tool_name](args)
                failed = isinstance(tool_res, dict) and tool_res.get("sent") is False
                return {"jsonrpc": "2.0", "id": req_id, "result": tool_result(tool_res, is_error=failed)}
            except Exception as ex:
                logging.error(f"Error executing MCP tool '{tool_name}': {ex}")
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error executing tool '{tool_name}'."}],
                        "isError": True
                    }
                }
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown tool '{tool_name}'. Available: {list(handlers.keys())}"}
            }

    # 6. Resources Discovery & Reading
    elif method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": MCP_RESOURCES}}

    elif method == "resources/read":
        uri = params.get("uri", "")
        res = handle_resource_read(uri)
        if "error" in res:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": res["error"]}}
        return {"jsonrpc": "2.0", "id": req_id, "result": res}

    # 7. Prompts Discovery & Getting
    elif method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": MCP_PROMPTS}}

    elif method == "prompts/get":
        prompt_name = params.get("name", "")
        prompt_args = params.get("arguments") or {}
        res = handle_prompt_get(prompt_name, prompt_args)
        if "error" in res:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": res["error"]}}
        return {"jsonrpc": "2.0", "id": req_id, "result": res}

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: '{method}'."}
    }


if __name__ == "__main__":
    import sys
    # Read JSON-RPC lines from stdin (Stdio MCP mode for Claude Desktop / Cursor)
    for line in sys.stdin:
        if line.strip():
            try:
                data = json.loads(line)
                response = process_mcp_request(data)
                if response is not None:
                    sys.stdout.write(json.dumps(response) + "\n")
                    sys.stdout.flush()
            except Exception as e:
                err_res = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(e)}}
                sys.stdout.write(json.dumps(err_res) + "\n")
                sys.stdout.flush()
