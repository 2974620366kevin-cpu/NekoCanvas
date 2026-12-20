import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import workbench as w


class RoomTests(unittest.TestCase):
    def test_local_history_and_order(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(w, 'PREFS', Path(tmp)/'preferences.json'):
            first = w.Desktop()
            rows = [{'turns':[{'brief':'花园','seed':'99'}]}]
            first.save_chats(rows,2)
            first.save_chats([],1)
            self.assertEqual(w.Desktop().chat_history(),rows)
            first.save_chats([],3)
            self.assertEqual(first.chat_history(),[])
            self.assertFalse(w.PREFS.exists())

    def test_cancel_chat_does_not_leave_busy_state(self):
        ui=w.Desktop()
        ui._pending.append((dict(id=10),))
        ui.control(10,'stop')
        self.assertFalse(ui._pending)
        self.assertTrue(ui._recent[0]['error'])
        self.assertEqual(ui._recent[0]['id'],10)

    def test_cards(self):
        for index in range(3):
            self.assertTrue(w.Desktop().sample('idea'+str(index)).startswith('data:image/webp;base64,'))
        for file in ('room.html','room.css','room.js'):
            self.assertTrue((w.ROOT/file).is_file())
