[Home](README.md) / Sources and rights

# Sources and rights

This independent repair project has no affiliation with or endorsement from Samsung, Renesas or the Bleak maintainers. Product names and trademarks identify compatible equipment. Their respective owners retain all rights.

## Firmware provenance

- Device family and manufacturer support — [Samsung Galaxy Fit SM-R370](https://www.samsung.com/de/support/model/SM-R370NZSADBT/)
- Version record — [Samsung firmware manifest](https://wsu-dms.samsungdm.com/common/support/firmware/downloadUrlList.do?prd_mdl_name=OFFICIAL-SM-R370-FW&loc=global), observed value `R370XXU0ATI1_TI1`
- Manufacturer endpoint recorded in that manifest — [OFFICIAL-SM-R370-TI1-FW.zip](https://wsu-dms.samsungdm.com/file/download?XmlIdx=210&file=OFFICIAL-SM-R370-TI1-FW.zip)
- Original ZIP size — 22,544,933 bytes

```text
d9ef7fab70e1efc5d3da35502d0b9908943f3b09d20e2af7bef5cc0727d11aab  OFFICIAL-SM-R370-TI1-FW.zip
```

The SHA-256 values were computed locally from the downloaded archive. They identify the bytes used in the successful run. They do not establish authorship, a manufacturer signature or permission to redistribute. Manufacturer URLs may change or expire. Obtain a copy only when authorized and reject mismatched files.

## Technical references

| Source | What it supports |
| --- | --- |
| [Samsung Galaxy Fit Plugin](https://play.google.com/store/apps/details?id=com.samsung.android.modenplugin) | Product identity. Version `2.2.06.24022741N` was examined for interoperability. The store listing does not document the transfer protocol. |
| [Dialog Semiconductor announcement](https://www.renesas.com/en/about/newsroom/dialog-semiconductor-adds-bluetooth-low-energy-connectivity-samsung-galaxy-fit) | Bluetooth hardware context for the Galaxy Fit |
| [Renesas software platform reference](https://lpccs-docs.renesas.com/um-b-092-da1469x_software_platform_reference/User_guides/User_guides.html#software-upgrade-over-the-air-suota) | General background on software updates over the air |
| [Bleak client API](https://bleak.readthedocs.io/en/latest/api/client.html) | GATT reads, writes and notifications |
| [Anonymized transfer record](docs/protocol.md) | Device-specific observations, reconstruction and post-reboot version check |

## Distribution and privacy

No Samsung firmware, APK, extracted vendor code, decompiled source, signing material or raw Bluetooth capture is included. Keep those files, personal builds, identifiers and local logs out of commits, issues and releases. A private repository does not grant distribution rights.

Rights to make backups or examine software for interoperability depend on local law, authorization and specific conditions. In the EU, see [Directive 2009/24/EC, Articles 4–6](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32009L0024). Review applicable terms before further distribution. This notice is informational and does not provide legal advice.

Third-party dependencies retain their own licenses. No redistribution license for the project code is granted here.
