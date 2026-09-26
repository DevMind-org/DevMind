from models.code_analyzer import analyze_file

result = analyze_file("test_project/calculator.py")

print("=" * 60)
print("CODE ANALYSIS")
print("=" * 60)
print(result)