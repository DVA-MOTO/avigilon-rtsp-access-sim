import type {SidebarsConfig} from '@docusaurus/plugin-content-docs';

const sidebars: SidebarsConfig = {
  docsSidebar: [
    'intro',
    {
      type: 'category',
      label: 'End-User & Hardware Guide',
      collapsed: false,
      items: [
        'user-guide/hardware-bom-and-wiring',
        'user-guide/installation-and-quickstart',
        'user-guide/vms-and-access-integration',
        'user-guide/known-issues-and-troubleshooting',
      ],
    },
    {
      type: 'category',
      label: 'Developer & Architecture Guide',
      collapsed: false,
      items: [
        'developer-guide/architecture-overview',
        'developer-guide/rtsp-media-and-pts-engine',
        'developer-guide/rp2040-firmware-and-serial-protocol',
        'developer-guide/watchdog-uac-and-packaging',
      ],
    },
  ],
};

export default sidebars;