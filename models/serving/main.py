from models.serving.code_analyzer import analyze_file

result = analyze_file("evaluation/benchmarks/fixtures/test_project/calculator.py")

print("=" * 60)
print("CODE ANALYSIS")
print("=" * 60)
print(result)