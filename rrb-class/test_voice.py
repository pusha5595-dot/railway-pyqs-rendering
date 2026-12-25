import os, tempfile, unittest, io
from unittest.mock import patch
import voice
from urllib.error import HTTPError
class VoiceTests(unittest.TestCase):
    def test_cache_and_lanes(self):
        f=io.BytesIO()
        with voice.wave.open(f,"wb") as w:
            w.setparams((1,2,24000,0,"NONE","NONE"))
            w.writeframes(bytes(96000))
        with tempfile.TemporaryDirectory() as tmp, patch.object(voice,"CACHE",voice.Path(tmp)), patch.dict(os.environ,{f"GEMINI_API_KEY_{i}":str(i) for i in range(1,11)},clear=True), patch.object(voice,"fetch",return_value=f.getvalue()) as fetch:
            voice.main()
            self.assertEqual(sorted(int(c.args[1]) for c in fetch.call_args_list),list(range(1,11)))
            voice.main()
            self.assertEqual(fetch.call_count,10)
            voice.file(voice.scenes()[2]).write_bytes(b'broken')
            voice.main()
            self.assertEqual(fetch.call_count,11)
            self.assertEqual(fetch.call_args.args[1],"3")
    def test_stop_on_quota(self):
        with patch.object(voice.request,'urlopen',side_effect=HTTPError('',429,'',{},None)) as fn:
            with self.assertRaisesRegex(RuntimeError,'429'):voice.fetch(b'{}','dummy')
            self.assertEqual(fn.call_count,1)
    def test_bounded_retry(self):
        with patch.object(voice.time,'sleep'),patch.object(voice.request,'urlopen',side_effect=HTTPError('',503,'',{},None)) as fn:
            with self.assertRaisesRegex(RuntimeError,'503'):voice.fetch(b'{}','dummy')
            self.assertEqual(fn.call_count,3)
if __name__=='__main__':unittest.main()
