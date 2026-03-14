import re
import json
import hcl2
from pathlib import Path


class SemanticTerraformAnalyzer:

    def __init__(self, log_file, terraform_directory=None):
        self.log = Path(log_file).read_text()
        self.tf_dir = terraform_directory

    # --------------------------------------------------
    # Provider Detection
    # --------------------------------------------------

    def detect_provider(self):

        providers = {
            "aws": r"hashicorp/aws",
            "azure": r"hashicorp/azurerm",
            "gcp": r"hashicorp/google"
        }

        for provider, pattern in providers.items():
            if re.search(pattern, self.log):
                return provider

        return "unknown"

    # --------------------------------------------------
    # Parse Terraform Files (AST)
    # --------------------------------------------------

    def parse_terraform_ast(self):

        resources = []
        modules = []

        if not self.tf_dir:
            return {"resources": resources, "modules": modules}

        tf_files = Path(self.tf_dir).glob("**/*.tf")

        for tf_file in tf_files:
            with open(tf_file) as f:
                try:
                    obj = hcl2.load(f)
                except Exception:
                    continue

            if "resource" in obj:
                for r in obj["resource"]:
                    for rtype, values in r.items():
                        for name, body in values.items():
                            resources.append({
                                "type": rtype,
                                "name": name,
                                "file": str(tf_file)
                            })

            if "module" in obj:
                for module in obj["module"]:
                    for name, body in module.items():
                        modules.append({
                            "module": name,
                            "source": body.get("source"),
                            "file": str(tf_file)
                        })

        return {
            "resources": resources,
            "modules": modules
        }

    # --------------------------------------------------
    # Extract Plan Signals
    # --------------------------------------------------

    def extract_plan_summary(self):

        match = re.search(
            r"Plan:\s+(\d+)\s+to add,\s+(\d+)\s+to change,\s+(\d+)\s+to destroy",
            self.log
        )

        if not match:
            return None

        return {
            "add": int(match.group(1)),
            "change": int(match.group(2)),
            "destroy": int(match.group(3))
        }

    # --------------------------------------------------
    # Extract Plan Resources
    # --------------------------------------------------

    def extract_plan_resources(self):

        matches = re.findall(
            r"#\s+([a-zA-Z0-9_\.\-]+)\s+will\s+be\s+(created|updated|destroyed)",
            self.log
        )

        resources = []

        for r in matches:
            resources.append({
                "resource": r[0],
                "action": r[1]
            })

        return resources

    # --------------------------------------------------
    # Extract Error Context
    # --------------------------------------------------

    def extract_error_context(self):

        blocks = re.findall(
            r"(Error:.*?)(?=\n\n|\Z)",
            self.log,
            re.DOTALL
        )

        errors = []

        for block in blocks:

            resource = None
            module_path = None
            file = None
            line = None

            r = re.search(r"with\s+([a-zA-Z0-9_\.\-]+)", block)
            if r:
                resource = r.group(1)

            m = re.search(r"(module\.[^\s]+)", block)
            if m:
                module_path = m.group(1)

            f = re.search(r"on\s+(.+\.tf)\s+line\s+(\d+)", block)
            if f:
                file = f.group(1)
                line = int(f.group(2))

            errors.append({
                "resource": resource,
                "module": module_path,
                "file": file,
                "line": line,
                "message": block.strip()
            })

        return errors

    # --------------------------------------------------
    # Extract IAM / Identity
    # --------------------------------------------------

    def extract_identity(self):

        aws = re.search(r"(arn:aws:[^\s]+)", self.log)
        if aws:
            return aws.group(1)

        azure = re.search(r"/subscriptions/[^\s]+", self.log)
        if azure:
            return azure.group(0)

        gcp = re.search(r"projects/[^\s]+", self.log)
        if gcp:
            return gcp.group(0)

        return None

    # --------------------------------------------------
    # Build Semantic Signals
    # --------------------------------------------------

    def build_semantic_summary(self):

        tf_ast = self.parse_terraform_ast()

        summary = {
            "provider": self.detect_provider(),
            "identity": self.extract_identity(),
            "plan_summary": self.extract_plan_summary(),
            "plan_resources": self.extract_plan_resources(),
            "terraform_resources": tf_ast["resources"],
            "modules": tf_ast["modules"],
            "errors": self.extract_error_context()
        }

        return summary

    # --------------------------------------------------
    # Generate Optimized LLM Prompt
    # --------------------------------------------------

    def build_llm_prompt(self):

        summary = self.build_semantic_summary()

        prompt = f"""
You are a Terraform infrastructure troubleshooting expert.

Analyze the Terraform Enterprise failure below.

Provider: {summary["provider"]}
Identity: {summary["identity"]}

Terraform Plan:
{summary["plan_summary"]}

Resources in Plan:
{json.dumps(summary["plan_resources"], indent=2)}

Terraform Modules:
{json.dumps(summary["modules"], indent=2)}

Errors:
{json.dumps(summary["errors"], indent=2)}

Provide:

1. Root cause
2. Why the failure occurred
3. Exact Terraform code fix
4. IAM / Cloud permission fix if applicable
5. Best practice recommendation
"""

        return prompt.strip()