XLIFF = """<?xml version="1.0"?>
<xliff xmlns="urn:oasis:names:tc:xliff:document:1.2" version="1.2">
  <file source-language="en" target-language="de" datatype="plaintext" original="t">
    <body>
      <trans-unit id="a">
        <source>Hi <x id="1"/>!</source>
        <target state="translated">Hallo <x id="1"/>!</target>
        <note>Greeting</note>
      </trans-unit>
      <trans-unit id="b">
        <source>Plain</source>
      </trans-unit>
    </body>
  </file>
</xliff>
"""

XLIFF_20 = """<?xml version="1.0"?>
<xliff xmlns="urn:oasis:names:tc:xliff:document:2.0" version="2.0" srcLang="en" trgLang="fr">
  <file id="f">
    <unit id="nav.home">
      <notes><note>Top bar</note></notes>
      <segment state="translated">
        <source>Home <ph id="1"/></source>
        <target>Accueil <ph id="1"/></target>
      </segment>
    </unit>
    <unit id="nav.back">
      <segment>
        <source>Back</source>
      </segment>
    </unit>
  </file>
</xliff>
"""
