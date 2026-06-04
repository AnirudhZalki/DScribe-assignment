import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
import random
from datetime import datetime, timedelta

def create_pdf(filename, patient_info, days):
    doc = SimpleDocTemplate(filename, pagesize=letter,
                            rightMargin=72, leftMargin=72,
                            topMargin=72, bottomMargin=18)
    
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='Center', alignment=1))
    styles.add(ParagraphStyle(name='SectionHeader', fontSize=14, spaceAfter=10, fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='SubHeader', fontSize=12, spaceAfter=6, fontName='Helvetica-Bold'))
    
    Story = []
    
    # 1. Admission Face Sheet
    Story.append(Paragraph("HOSPITAL ADMISSION RECORD", styles['Title']))
    Story.append(Spacer(1, 0.2 * inch))
    
    Story.append(Paragraph("PATIENT DEMOGRAPHICS", styles['SectionHeader']))
    Story.append(Paragraph(f"Name: {patient_info['name']}", styles['Normal']))
    Story.append(Paragraph(f"Age: {patient_info['age']} years", styles['Normal']))
    Story.append(Paragraph(f"Gender: {patient_info['gender']}", styles['Normal']))
    Story.append(Paragraph(f"MRN: {patient_info['mrn']}", styles['Normal']))
    Story.append(Paragraph(f"Admission Date: {patient_info['admission_date'].strftime('%Y-%m-%d')}", styles['Normal']))
    Story.append(Spacer(1, 0.2 * inch))
    
    Story.append(Paragraph("PRESENTING COMPLAINTS", styles['SectionHeader']))
    Story.append(Paragraph(patient_info['complaints'], styles['Normal']))
    Story.append(Spacer(1, 0.2 * inch))
    
    Story.append(Paragraph("INITIAL DIAGNOSES", styles['SectionHeader']))
    Story.append(Paragraph(patient_info['initial_dx'], styles['Normal']))
    Story.append(PageBreak())
    
    current_date = patient_info['admission_date']
    
    for day in range(1, days + 1):
        date_str = current_date.strftime('%Y-%m-%d')
        
        # --- Physician Progress Note ---
        Story.append(Paragraph(f"PHYSICIAN PROGRESS NOTE - DAY {day} ({date_str})", styles['SectionHeader']))
        Story.append(Paragraph("SUBJECTIVE:", styles['SubHeader']))
        Story.append(Paragraph(random.choice(patient_info['subjective_pool']), styles['Normal']))
        Story.append(Spacer(1, 0.1 * inch))
        Story.append(Paragraph("OBJECTIVE:", styles['SubHeader']))
        Story.append(Paragraph(random.choice(patient_info['objective_pool']), styles['Normal']))
        Story.append(Spacer(1, 0.1 * inch))
        Story.append(Paragraph("ASSESSMENT & PLAN:", styles['SubHeader']))
        Story.append(Paragraph(random.choice(patient_info['plan_pool']), styles['Normal']))
        Story.append(PageBreak())
        
        # --- Nursing Flowsheet (Page 1) ---
        Story.append(Paragraph(f"NURSING FLOWSHEET - DAY {day} ({date_str})", styles['SectionHeader']))
        for shift in ["Morning Shift (0800)", "Evening Shift (1600)", "Night Shift (0000)"]:
            Story.append(Paragraph(shift, styles['SubHeader']))
            hr = random.randint(*patient_info['hr_range'])
            bp_sys = random.randint(*patient_info['bp_sys_range'])
            bp_dia = random.randint(*patient_info['bp_dia_range'])
            spo2 = random.randint(*patient_info['spo2_range'])
            temp = round(random.uniform(*patient_info['temp_range']), 1)
            
            Story.append(Paragraph(f"Vitals: HR {hr} bpm | BP {bp_sys}/{bp_dia} mmHg | SpO2 {spo2}% | Temp {temp}°F", styles['Normal']))
            Story.append(Paragraph("Notes: " + random.choice(patient_info['nurse_notes_pool']), styles['Normal']))
            Story.append(Spacer(1, 0.1 * inch))
        Story.append(PageBreak())
        
        # --- Laboratory Results ---
        Story.append(Paragraph(f"LABORATORY REPORT - DAY {day} ({date_str})", styles['SectionHeader']))
        
        Story.append(Paragraph("COMPLETE BLOOD COUNT (CBC)", styles['SubHeader']))
        wbc = round(random.uniform(*patient_info['wbc_range']), 1)
        hgb = round(random.uniform(*patient_info['hgb_range']), 1)
        plt = random.randint(*patient_info['plt_range'])
        Story.append(Paragraph(f"WBC: {wbc} K/uL (Ref: 4.5-11.0)", styles['Normal']))
        Story.append(Paragraph(f"HGB: {hgb} g/dL (Ref: 13.5-17.5)", styles['Normal']))
        Story.append(Paragraph(f"PLT: {plt} K/uL (Ref: 150-450)", styles['Normal']))
        Story.append(Spacer(1, 0.1 * inch))
        
        Story.append(Paragraph("BASIC METABOLIC PANEL (BMP)", styles['SubHeader']))
        na = random.randint(*patient_info['na_range'])
        k = round(random.uniform(*patient_info['k_range']), 1)
        creatinine = round(random.uniform(*patient_info['cr_range']), 2)
        Story.append(Paragraph(f"Sodium: {na} mmol/L (Ref: 136-145)", styles['Normal']))
        Story.append(Paragraph(f"Potassium: {k} mmol/L (Ref: 3.5-5.0)", styles['Normal']))
        Story.append(Paragraph(f"Creatinine: {creatinine} mg/dL (Ref: 0.6-1.2)", styles['Normal']))
        
        # Inject occasional critical lab
        if day == 5 and patient_info['name'] == 'Robert Chen':
            Story.append(Paragraph("Potassium: 6.3 mmol/L (Ref: 3.5-5.0) *** CRITICAL HIGH ***", styles['Normal']))
        
        Story.append(PageBreak())
        
        # --- Medication Administration Record ---
        Story.append(Paragraph(f"MEDICATION ADMINISTRATION RECORD (MAR) - DAY {day} ({date_str})", styles['SectionHeader']))
        for med in patient_info['meds']:
            Story.append(Paragraph(f"Medication: {med['name']} | Dose: {med['dose']} | Route: {med['route']} | Freq: {med['freq']}", styles['SubHeader']))
            
            # Inject nurse discrepancy on Day 3 for patient 4
            if day == 3 and patient_info['name'] == 'Michael Torres' and 'Meropenem' in med['name']:
                Story.append(Paragraph(f"Administered: {med['name']} 500mg IV q8h (DISCREPANCY: Prescribed was 1g)", styles['Normal']))
            else:
                Story.append(Paragraph(f"Administered: Given as prescribed.", styles['Normal']))
            Story.append(Spacer(1, 0.1 * inch))
        Story.append(PageBreak())
        
        # Add specialist consult on day 7
        if day == 7:
            Story.append(Paragraph(f"SPECIALIST CONSULTATION - DAY {day} ({date_str})", styles['SectionHeader']))
            Story.append(Paragraph("Consulting Service: " + patient_info['consult_service'], styles['SubHeader']))
            Story.append(Paragraph(patient_info['consult_note'], styles['Normal']))
            Story.append(PageBreak())
            
        current_date += timedelta(days=1)
        
    # --- Discharge Summary ---
    Story.append(Paragraph("DISCHARGE PLANNING & SUMMARY", styles['SectionHeader']))
    Story.append(Paragraph(f"Discharge Date: {current_date.strftime('%Y-%m-%d')}", styles['Normal']))
    Story.append(Spacer(1, 0.2 * inch))
    Story.append(Paragraph("DISCHARGE DIAGNOSES:", styles['SubHeader']))
    Story.append(Paragraph(patient_info['discharge_dx'], styles['Normal']))
    Story.append(Spacer(1, 0.2 * inch))
    Story.append(Paragraph("DISCHARGE MEDICATIONS:", styles['SubHeader']))
    for med in patient_info['discharge_meds']:
        Story.append(Paragraph(f"- {med}", styles['Normal']))
    
    doc.build(Story)
    print(f"Generated {filename}")

if __name__ == "__main__":
    base_date = datetime(2026, 5, 1)
    
    # PATIENT 3
    p3 = {
        'name': 'Sarah Jenkins', 'age': 65, 'gender': 'Female', 'mrn': 'MRN-88291',
        'admission_date': base_date,
        'complaints': 'Severe shortness of breath, fever, and persistent cough for 5 days. Worsening hypoxia.',
        'initial_dx': 'Severe COVID-19 Pneumonia, ARDS, Hypoxic Respiratory Failure.',
        'subjective_pool': [
            'Patient remains sedated and paralyzed. Intubated.',
            'Minimal spontaneous eye opening. Tolerating vent settings.',
            'Sedation paused, patient agitated and asynchronous with ventilator.',
            'Patient communicating with nods, passing SBT.'
        ],
        'objective_pool': [
            'Vent: PCV, PIP 30, PEEP 12, FiO2 60%. Bilateral crackles.',
            'Vent: PRVC, PEEP 10, FiO2 50%. ABG shows compensated resp acidosis.',
            'CXR shows diffuse bilateral infiltrates, unchanged.',
            'Extubated to high-flow nasal cannula at 40L/min.'
        ],
        'plan_pool': [
            'Continue lung-protective ventilation. Proning protocol.',
            'Wean sedation. Diuresis with furosemide.',
            'Complete course of Dexamethasone and Remdesivir.',
            'Transfer to step-down unit. Wean oxygen.'
        ],
        'nurse_notes_pool': [
            'Turned and positioned. Suctioned copious thick secretions.',
            'Foley draining adequate clear yellow urine.',
            'Arterial line dressing changed.',
            'Patient resting comfortably, no acute distress.'
        ],
        'hr_range': (80, 115), 'bp_sys_range': (90, 140), 'bp_dia_range': (50, 85), 
        'spo2_range': (88, 95), 'temp_range': (98.0, 101.5),
        'wbc_range': (12.0, 18.0), 'hgb_range': (10.0, 12.5), 'plt_range': (200, 350),
        'na_range': (135, 145), 'k_range': (3.5, 4.5), 'cr_range': (0.8, 1.3),
        'meds': [
            {'name': 'Propofol', 'dose': '10-50 mcg/kg/min', 'route': 'IV', 'freq': 'Continuous'},
            {'name': 'Fentanyl', 'dose': '25-100 mcg/hr', 'route': 'IV', 'freq': 'Continuous'},
            {'name': 'Dexamethasone', 'dose': '6 mg', 'route': 'IV', 'freq': 'Daily'},
            {'name': 'Enoxaparin', 'dose': '40 mg', 'route': 'SC', 'freq': 'Daily'}
        ],
        'consult_service': 'Pulmonology',
        'consult_note': 'Impression: Resolving ARDS secondary to COVID-19. Recommend aggressive pulmonary hygiene, structured ventilator weaning protocol. Will follow daily.',
        'discharge_dx': 'COVID-19 Pneumonia (Resolved), ARDS (Recovered), Critical Illness Myopathy.',
        'discharge_meds': ['Apixaban 2.5mg PO BID', 'Pantoprazole 40mg PO Daily', 'Albuterol Inhaler 2 puffs q4h PRN']
    }
    
    # PATIENT 4
    p4 = {
        'name': 'Michael Torres', 'age': 45, 'gender': 'Male', 'mrn': 'MRN-33412',
        'admission_date': base_date,
        'complaints': 'Excruciating epigastric pain radiating to back, intractable vomiting for 24 hours.',
        'initial_dx': 'Acute Severe Necrotizing Pancreatitis, SIRS.',
        'subjective_pool': [
            'Patient reports severe abdominal pain, 9/10.',
            'Nausea improved, but pain persists with movement.',
            'Feeling febrile, chills overnight.',
            'Tolerating clear liquids, pain manageable on oral meds.'
        ],
        'objective_pool': [
            'Abdomen distended, exquisitely tender in epigastrium. No rebound.',
            'CT shows 50% pancreatic necrosis, newly developing fluid collections.',
            'Wound vac output serosanguinous. Drain output 50cc purulent fluid.',
            'Abdomen soft, bowel sounds present in all four quadrants.'
        ],
        'plan_pool': [
            'Aggressive IV fluid resuscitation. NPO. PCA pump for pain.',
            'Start broad-spectrum antibiotics (Meropenem) for presumed infected necrosis.',
            'Surgery consult for necrosectomy if no improvement.',
            'Advance diet slowly. Transition to oral analgesics.'
        ],
        'nurse_notes_pool': [
            'PCA pump refilled. Patient using PCA frequently.',
            'NG tube placed to low intermittent suction. Output 300cc bilious.',
            'JP drain emptied, site clean and dry.',
            'Patient ambulated in hallway with assistance.'
        ],
        'hr_range': (100, 130), 'bp_sys_range': (85, 110), 'bp_dia_range': (45, 65), 
        'spo2_range': (94, 99), 'temp_range': (99.0, 102.8),
        'wbc_range': (18.0, 25.0), 'hgb_range': (13.0, 15.0), 'plt_range': (150, 250),
        'na_range': (132, 138), 'k_range': (3.2, 4.0), 'cr_range': (1.2, 2.5),
        'meds': [
            {'name': 'Lactated Ringers', 'dose': '250 cc/hr', 'route': 'IV', 'freq': 'Continuous'},
            {'name': 'Hydromorphone PCA', 'dose': '0.2 mg', 'route': 'IV', 'freq': 'q10min PRN'},
            {'name': 'Meropenem', 'dose': '1 g', 'route': 'IV', 'freq': 'q8h'},
            {'name': 'Pantoprazole', 'dose': '40 mg', 'route': 'IV', 'freq': 'Daily'}
        ],
        'consult_service': 'General Surgery',
        'consult_note': 'Impression: Infected pancreatic necrosis. Plan for step-up approach. Interventional radiology to place percutaneous drains today. If no clinical improvement, will schedule for VARD (Video-Assisted Retroperitoneal Debridement).',
        'discharge_dx': 'Acute Necrotizing Pancreatitis (Infected), Sepsis (Resolved), Acute Kidney Injury (Resolved).',
        'discharge_meds': ['Creon 24,000 units PO with meals', 'Oxycodone 5mg PO q6h PRN pain', 'Ciprofloxacin 500mg PO BID']
    }
    
    # PATIENT 5
    p5 = {
        'name': 'Robert Chen', 'age': 78, 'gender': 'Male', 'mrn': 'MRN-11099',
        'admission_date': base_date,
        'complaints': 'Progressive lower extremity edema, orthopnea, weight gain of 15 lbs over 2 weeks.',
        'initial_dx': 'Acute Decompensated Congestive Heart Failure, Atrial Fibrillation with RVR, AKI.',
        'subjective_pool': [
            'Patient reports severe shortness of breath when lying flat.',
            'Breathing slightly easier, but legs still very swollen.',
            'Complains of palpitations and dizzy spells.',
            'Feels much better, walking to bathroom without getting winded.'
        ],
        'objective_pool': [
            'JVP elevated to mandible. 3+ pitting edema to thighs. Bilateral crackles.',
            'ECG shows Atrial Fibrillation rate 130s. No ischemic changes.',
            'Urine output 3.5L after Lasix bolus. Edema decreasing.',
            'Rhythm controlled (Afib rate 80s). Lungs clear to auscultation.'
        ],
        'plan_pool': [
            'IV Furosemide 80mg BID. Strict I/O. Daily weights.',
            'Start Amiodarone drip for rate control. Hold home Metoprolol.',
            'Monitor renal function closely with aggressive diuresis.',
            'Transition to oral Torsemide. Resume home medications.'
        ],
        'nurse_notes_pool': [
            'Strict I/O maintained. Output > Input by 1.2L this shift.',
            'Patient resting in chair, head of bed elevated.',
            'Telemetry shows Afib with RVR, MD notified.',
            'Weight down 2.5 kg from admission.'
        ],
        'hr_range': (80, 140), 'bp_sys_range': (110, 160), 'bp_dia_range': (60, 90), 
        'spo2_range': (88, 94), 'temp_range': (97.5, 99.0),
        'wbc_range': (6.0, 9.0), 'hgb_range': (9.5, 11.0), 'plt_range': (120, 180),
        'na_range': (130, 136), 'k_range': (4.0, 6.5), 'cr_range': (1.8, 3.5),
        'meds': [
            {'name': 'Furosemide', 'dose': '80 mg', 'route': 'IV', 'freq': 'BID'},
            {'name': 'Amiodarone', 'dose': '1 mg/min', 'route': 'IV', 'freq': 'Continuous'},
            {'name': 'Heparin', 'dose': '12 units/kg/hr', 'route': 'IV', 'freq': 'Continuous'},
            {'name': 'Spironolactone', 'dose': '25 mg', 'route': 'PO', 'freq': 'Daily'}
        ],
        'consult_service': 'Cardiology',
        'consult_note': 'Impression: ADHF with Afib RVR. High risk given baseline CKD. Proceed with aggressive diuresis. If rate not controlled, consider TEE and cardioversion. Discontinue Spironolactone due to rising potassium.',
        'discharge_dx': 'Acute on Chronic Systolic Heart Failure, Atrial Fibrillation, Acute Kidney Injury (improved), Hyperkalemia (resolved).',
        'discharge_meds': ['Torsemide 40mg PO Daily', 'Metoprolol Succinate 50mg PO Daily', 'Apixaban 5mg PO BID', 'Empagliflozin 10mg PO Daily']
    }
    
    os.makedirs('patients/patient_3', exist_ok=True)
    os.makedirs('patients/patient_4', exist_ok=True)
    os.makedirs('patients/patient_5', exist_ok=True)
    
    create_pdf('patients/patient_3/patient_3.pdf', p3, days=15)
    create_pdf('patients/patient_4/patient_4.pdf', p4, days=16)
    create_pdf('patients/patient_5/patient_5.pdf', p5, days=14)
