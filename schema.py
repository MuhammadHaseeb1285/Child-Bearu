"""Every record type and its fields. Forms, lists, exports and PDFs are all built from this."""


def F(name, label, type="text", required=True, **extra):
    return {"name": name, "label": label, "type": type, "required": required, **extra}


CHILD = F("child_id", "Child", "child")
THERAPIES = ["Clinical Interview", "Behavior Therapy", "Motivational Interviewing", "Family Tracing", "Psychoeducation",
             "Cognitive Therapy", "Life Skill Training", "Rapport Building", "Support Therapy", "Formal Education"]
GENDERS = ["Boy", "Girl", "Other"]

# kind: title, short description, colour, sections of fields, which field dates the record
TYPES = {
    "child_registration": {
        "title": "Child Registration", "one": "registration", "about": "Admit a child to the centre.", "colour": "teal", "date": "admission_date",
        "sections": [("The child", [F("child_name", "Child's name"), F("father_name", "Father's name")]),
                     ("Admission", [F("admission_date", "Date of admission", "date"), F("admission_location", "Place of admission"),
                                    F("child_photo", "Photograph", "photo", required=False)])]},
    "initial_assessment": {
        "title": "Initial Assessment", "one": "assessment", "about": "The first full picture of a child and their family.", "colour": "marigold", "date": "created_at",
        "sections": [
            ("The child", [CHILD, F("registration_no", "Registration number"), F("gender", "Gender", "choice", options=GENDERS),
                           F("age", "Age", "number"), F("religion", "Religion"), F("education", "Education"),
                           F("birth_order", "Birth order"), F("repeater", "Repeater", "choice", options=["No", "Yes"]),
                           F("occupation", "Occupation", required=False), F("category", "Category")]),
            ("Family", [F("father_name", "Father's name"), F("father_occupation", "Father's occupation", required=False),
                        F("mother_name", "Mother's name"), F("mother_occupation", "Mother's occupation", required=False),
                        F("siblings_count", "Number of siblings", "number"), F("siblings_details", "About the siblings", "long", required=False),
                        F("relations_with_parents", "Relations with parents", "long"), F("home_address", "Home address"),
                        F("contact_no", "Contact number")]),
            ("Concerns", [F("abuse_history", "Brief history of abuse", "long", required=False),
                          F("significant_complaint", "Any significant complaint", "long", required=False),
                          F("work_history", "Work history of the child", "long", required=False),
                          F("remarks", "Remarks", "long"), F("forward_to", "Forward to", required=False)])]},
    "case_history": {
        "title": "Case History", "one": "case history", "about": "Background, health and the therapies used.", "colour": "coral", "date": "created_at",
        "sections": [
            ("Admission", [CHILD, F("gender", "Gender", "choice", options=GENDERS), F("age", "Age", "number"),
                           F("admission_source", "Admission source"), F("abuse_status", "Status (abuse or neglect)", required=False),
                           F("parental_status", "Parental status", required=False), F("siblings_in_cpi", "Other siblings in CPI", required=False),
                           F("duration", "Duration", required=False)]),
            ("History", [F("family_history", "Family history", "long"), F("medical_history", "Medical history", "long"),
                         F("psychological_history", "Psychological history", "long")]),
            ("Therapeutic history", [F("therapeutic_history", "Therapies used", "many", required=False, options=THERAPIES)])]},
    "counselling_sessions": {
        "title": "Counselling Session", "one": "session", "about": "Notes and outcomes from a counsellor.", "colour": "plum", "date": "session_date",
        "sections": [("Session", [CHILD, F("counsellor_name", "Counsellor"), F("session_date", "Date", "date"),
                                  F("session_notes", "Session notes", "long"), F("outcomes", "Outcomes", "long")])]},
    "individual_sessions": {
        "title": "Individual Session", "one": "individual session", "about": "One-to-one time with a child.", "colour": "sky", "date": "session_date",
        "sections": [("Session", [CHILD, F("session_date", "Date", "date"), F("session_details", "What happened", "long")])]},
    "group_sessions": {
        "title": "Group Session", "one": "group session", "about": "Activities with several children together.", "colour": "leaf", "date": "session_date",
        "sections": [("Session", [F("child_ids", "Children who took part", "children"), F("session_date", "Date", "date"),
                                  F("session_details", "What happened", "long")])]},
    "family_counselling": {
        "title": "Family Counselling", "one": "family session", "about": "Meetings with parents and relatives.", "colour": "marigold", "date": "session_date",
        "sections": [("Family", [F("child_id", "Child", "child", required=False), F("family_name", "Family name"), F("father_name", "Father's name"),
                                 F("mother_name", "Mother's name"), F("session_date", "Date", "date"), F("session_details", "Session details", "long")])]},
    "staff_counselling": {
        "title": "Staff Counselling", "one": "staff session", "about": "Support and guidance for the team.", "colour": "plum", "date": "created_at",
        "sections": [("Session", [F("staff_role", "Staff role", "choice", options=["Teacher", "Attendant", "Manager", "Principal", "Others"]),
                                  F("session_activity", "Session activity", "long")])]},
    "cpi_visits": {
        "title": "CPI Visit", "one": "CPI visit", "about": "Record a CPI visit.", "colour": "teal", "date": "visit_date",
        "sections": [("Visit", [F("visit_date", "Date", "date"), F("officer", "Visiting officer", required=False), F("notes", "Notes", "long", required=False)])]},
    "csp_visits": {
        "title": "CSP Visit", "one": "CSP visit", "about": "Record a CSP visit.", "colour": "sky", "date": "visit_date",
        "sections": [("Visit", [F("visit_date", "Date", "date"), F("officer", "Visiting officer", required=False), F("notes", "Notes", "long", required=False)])]},
}


def fields(kind):
    return [field for _, group in TYPES[kind]["sections"] for field in group]
