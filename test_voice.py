import unittest
from unittest.mock import Mock

import voice


class SpeechTests(unittest.TestCase):
    def test_speech(self):
        s = voice.Speech()
        s.dll = Mock()
        s.dll.nvdaController_testIfRunning.return_value = 1722
        self.assertFalse(s.deliver("test"))
        s.dll.nvdaController_speakText.assert_not_called()
        s.dll.nvdaController_testIfRunning.return_value = 0
        s.dll.nvdaController_speakText.return_value = 0
        self.assertTrue(s.deliver("Backup created"))
        s.dll.nvdaController_speakText.assert_called_once_with("Backup created")
        s.close()
