import sys
from semantic_tf_analyzer import SemanticTerraformAnalyzer

log_file = sys.argv[1]
tf_dir = sys.argv[2]

analyzer = SemanticTerraformAnalyzer(log_file, tf_dir)

summary = analyzer.build_semantic_summary()

print("=== Semantic Signals ===")
print(summary)

print("\n=== LLM Prompt ===")
print(analyzer.build_llm_prompt())