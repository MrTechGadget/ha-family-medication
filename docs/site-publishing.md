# Documentation website

D26: the repository Markdown is canonical. The Material for MkDocs site is a development preview until a validated software release exists. No real household data, local configuration, archives, or generated installation bundles are published.

## Build

On a development computer with Python 3.13, Node.js, and Chrome/Chromium, install the pinned direct tools:

```bash
python -m pip install -r tools/requirements-docs.txt
PUPPETEER_SKIP_DOWNLOAD=true npm install -g @mermaid-js/mermaid-cli@12.2.0
python tools/build_docs_site.py --chrome /usr/bin/google-chrome
```

Adjust the browser path for the local system. The builder stages only named tracked public Markdown and license texts, resolves other repository links to the exact source revision, renders Mermaid to static SVG (syntax errors fail the build), and invokes strict MkDocs. The My Home Assistant blueprint import badges are rewritten to the exact built source commit, so a version-matched bundle can be used without silently importing newer development code. Output is .docs-build/site. Direct tool versions are pinned; transitive packages are not fully locked. CI runs the same build in the existing repository validation job.

## Live interface screenshots

For installation and user-guide updates, use the reviewed native UI screenshot set from the disposable CI instance. See the [capture, review and retention procedure](screenshots/README.md). Only approved manifest-listed images are staged by the static site builder. Re-capture after relevant interface changes; never embed expiring CI artifact links as images.

## Publishing

Enable GitHub Pages with Source set to GitHub Actions in repository Settings → Pages, if not already configured. After a merge to main, the CI workflow runs the three Python test jobs and repository validation; only when all succeed does it call the reusable Documentation Pages workflow. The deployment rebuilds the exact validated revision with the same checks before uploading and deploying the static site. It refuses an obsolete main revision before deployment. Pull requests validate but never publish. To manually rebuild and publish, run the CI workflow on main using Run workflow; the same checks must pass. The site labels the development preview and exact source commit. Confirm the deployment URL from the workflow output; do not announce a live site before successful deployment. No HA deployment is involved.

For release documentation, build from the exact release tag and retain the generated static site with release artifacts; the public main site remains a development preview. A multi-version website selector and automatic tag publishing are future work.

Documentation: [CC-BY-SA-4.0](../LICENSES/CC-BY-SA-4.0.txt).
