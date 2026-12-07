import unittest

ALLOWED_SUBJECTS = {
    "Person",
    "EthnicGroup",
    "PoliticalEntity",
    "Organization"
}

ALLOWED_ROLES = {
    "进攻方",
    "被攻击方",
    "参战方",
    "支援方",
    "调停方",
    "其他",
    "不详"
}

def validate(record):
    errors = []

    predicate = record.get("predicate")
    subject = record.get("subject_type")
    obj = record.get("object_type")
    role = record.get("event_participant_role")
    evidence = record.get("evidence_id")

    # V04 / EV01 / EV02
    if predicate == "PARTICIPATED_IN":
        if subject not in ALLOWED_SUBJECTS:
            errors.append("EV02_SUBJECT_TYPE")

        if obj != "HistoricalEvent":
            errors.append("EV01_OBJECT_TYPE")

        if role and role not in ALLOWED_ROLES:
            errors.append("EV04_INVALID_ROLE")

        if role and not evidence:
            errors.append("EV05_ROLE_EVIDENCE")

    else:
        if role:
            errors.append("EV03_ROLE_NOT_APPLICABLE")

    # V06
    if not evidence:
        errors.append("V06_MISSING_EVIDENCE")

    return errors


class TestV12(unittest.TestCase):

    def record(self, **kwargs):
        base = {
            "predicate": "PARTICIPATED_IN",
            "subject_type": "Person",
            "object_type": "HistoricalEvent",
            "event_participant_role": "",
            "evidence_id": "E001"
        }
        base.update(kwargs)
        return base

    def test_01_person(self):
        self.assertEqual(
            validate(self.record()), []
        )

    def test_02_political_entity(self):
        self.assertEqual(
            validate(self.record(
                subject_type="PoliticalEntity"
            )), []
        )

    def test_03_organization(self):
        self.assertEqual(
            validate(self.record(
                subject_type="Organization"
            )), []
        )

    def test_04_ethnic_group(self):
        self.assertEqual(
            validate(self.record(
                subject_type="EthnicGroup"
            )), []
        )

    def test_05_invalid_subject(self):
        self.assertIn(
            "EV02_SUBJECT_TYPE",
            validate(self.record(
                subject_type="Document"
            ))
        )

    def test_06_invalid_object(self):
        self.assertIn(
            "EV01_OBJECT_TYPE",
            validate(self.record(
                object_type="Place"
            ))
        )

    def test_07_role_on_other_relation(self):
        self.assertIn(
            "EV03_ROLE_NOT_APPLICABLE",
            validate(self.record(
                predicate="LOCATED_IN",
                event_participant_role="进攻方"
            ))
        )

    def test_08_invalid_role(self):
        self.assertIn(
            "EV04_INVALID_ROLE",
            validate(self.record(
                event_participant_role="皇帝"
            ))
        )

    def test_09_missing_evidence(self):
        self.assertIn(
            "V06_MISSING_EVIDENCE",
            validate(self.record(
                evidence_id=""
            ))
        )

    def test_10_multiple_participants(self):
        participants = [
            self.record(subject_type="PoliticalEntity"),
            self.record(subject_type="PoliticalEntity"),
            self.record(subject_type="Organization")
        ]

        for item in participants:
            self.assertEqual(validate(item), [])

    def test_11_v11_legacy_record(self):
        legacy = self.record()
        legacy.pop("event_participant_role")

        self.assertEqual(validate(legacy), [])

    def test_12_event_role_evidence(self):
        errors = validate(self.record(
            event_participant_role="进攻方",
            evidence_id=""
        ))

        self.assertIn("EV05_ROLE_EVIDENCE", errors)
        self.assertIn("V06_MISSING_EVIDENCE", errors)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestV12)
    result = unittest.TextTestRunner(verbosity=2).run(suite)

    print("\n===== V1.2自动化测试结果 =====")
    print("测试总数:", result.testsRun)
    print("成功:", result.testsRun - len(result.failures) - len(result.errors))
    print("失败:", len(result.failures))
    print("错误:", len(result.errors))

    if not result.wasSuccessful():
        raise SystemExit(1)
