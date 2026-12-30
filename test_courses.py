import unittest
from unittest.mock import patch

import courses
import watch_pe
from course_fields import SUBMIT


class CourseTests(unittest.TestCase):
    def setUp(self):
        self.context = dict.fromkeys(SUBMIT, "0")
        self.item = dict(kch="A001", kch_id="internal", kcmc="示例", xf="1",
                         jxb_id="parent", jxbzls="1", xxkbj="0", cxbj="0")
        self.row = dict(jxb_id="parent", do_jxb_id="submit-id")

    def test_section_join(self):
        other = dict(self.item, jxb_id="other")
        with patch.object(courses, "sections", return_value=[{"jxb_id": "other"}, self.row]):
            pairs = list(courses.options(None, {}, [self.item, other]))
        self.assertEqual(pairs[0][1], self.row)

    def test_identifiers(self):
        data = courses.payload(self.context, self.item, self.row)
        self.assertEqual(data["kch_id"], "internal")
        self.assertEqual(data["jxb_ids"], "submit-id")
        with self.assertRaises(ValueError):
            courses.payload(self.context, self.item, dict(self.row, jxb_id="different"))

    def test_linked_sections(self):
        self.item["jxbzls"] = "2"
        with self.assertRaises(ValueError):
            courses.payload(self.context, self.item, self.row)
        lab = dict(fjxb_id="parent", do_jxb_id="lab")
        data = courses.payload(self.context, self.item, self.row, [lab])
        self.assertEqual(data["jxb_ids"], "submit-id,lab")

    def test_timeout_only_rechecks(self):
        with (patch.object(watch_pe, "submit_once", side_effect=TimeoutError) as send,
              patch.object(watch_pe, "selected", side_effect=[False, True]) as read,
              patch.object(watch_pe.time, "sleep"), patch.object(watch_pe, "log"),
              patch.object(watch_pe, "target", {"jxbmc": "test"}, create=True)):
            watch_pe.submit(None, self.context, self.item, self.row)
        send.assert_called_once()
        self.assertEqual(read.call_count, 2)
