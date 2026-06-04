"""Quick test of Part 2 learning loop"""
from simulated_reviewer import apply_reviewer
from learning import normalised_reward, update_memory, print_improvement_report

draft = (
    "Principal Diagnosis: Acute Gastroenteritis\n"
    "Discharge medications: TAB. RACIPER 40MG\n"
    "Patient discharged at request."
)
edited = apply_reviewer(draft)
print("=== DRAFT ===")
print(draft)
print("\n=== REVIEWER EDITED ===")
print(edited)
r = normalised_reward(draft, edited)
print(f"\nReward: {r}")
metrics = update_memory(draft, edited)
print("Metrics:", metrics)
print_improvement_report()
