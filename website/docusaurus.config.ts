import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

const repoFull = process.env.GITHUB_REPOSITORY || 'avigilon-tools/avigilon-rtsp-access-sim';
const [repoOwner, repoName] = repoFull.split('/');
const isGhActions = Boolean(process.env.GITHUB_ACTIONS);

const config: Config = {
  title: 'Avigilon Simulator: RTSP Streamer & Access',
  tagline: 'PTS-Synchronized Video Loops & Optically Isolated Wiegand Card Triggers for Avigilon Unity & Alta',
  favicon: 'img/favicon.ico',
  url: `https://${repoOwner}.github.io`,
  baseUrl: isGhActions ? `/${repoName}/` : '/',
  organizationName: repoOwner,
  projectName: repoName,
  trailingSlash: false,
  onBrokenLinks: 'warn',
  onBrokenMarkdownLinks: 'warn',
  i18n: { defaultLocale: 'en', locales: ['en'] },
  markdown: { mermaid: true },
  themes: ['@docusaurus/theme-mermaid'],
  presets: [
    [
      'classic',
      {
        docs: { routeBasePath: '/', sidebarPath: './sidebars.ts' },
        blog: false,
        theme: { customCss: './src/css/custom.css' },
      } satisfies Preset.Options,
    ],
  ],
  themeConfig: {
    colorMode: { defaultMode: 'dark', disableSwitch: false, respectPrefersColorScheme: false },
    mermaid: { theme: { light: 'neutral', dark: 'dark' } },
    navbar: {
      title: 'Avigilon Simulator: RTSP & Access',
      logo: { alt: 'Avigilon Simulator Logo', src: 'img/logo.png' },
      items: [
        { type: 'docSidebar', sidebarId: 'docsSidebar', position: 'left', label: 'Documentation' },
        { href: `https://github.com/${repoOwner}/${repoName}/releases`, label: 'Download Installer', position: 'right' },
        { href: `https://github.com/${repoOwner}/${repoName}`, label: 'GitHub Repo', position: 'right' },
      ],
    },
    footer: {
      style: 'dark',
      copyright: 'Avigilon Simulator RTSP Streamer & Access — Hosted Static Docusaurus v3 Portal with Interactive Block Diagrams.',
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
      additionalLanguages: ['powershell', 'cpp', 'python', 'json', 'bash'],
    },
  } satisfies Preset.ThemeConfig,
};

export default config;