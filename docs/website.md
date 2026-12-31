# Interactive project guide

[Visit the website](https://jovenqvq.github.io/personalized-agent/) · [Run the local agent](agent.md) · [Study the course](course.md)

The public site is a deterministic teaching interface. Its JavaScript simulates three workflows using fixed example data. It never requests a private link, contacts the local agent or loads model weights. Interactions stay in page memory. The local Python app provides model inference, real SQLite transactions, user attachments and saved conversations.

| Interaction | Public behavior | Implementation to compare |
| --- | --- | --- |
| [Find a focus block](https://jovenqvq.github.io/personalized-agent/#tools) | Select a duration and any subset of four busy intervals. See the first available block, including the no-fit case. | [Same-day scheduling](../personal_agent/tools.py) |
| [Approve a preference](https://jovenqvq.github.io/personalized-agent/#memory) | Compare a draft with a saved value. Hiding a memory preserves its value. Forgetting removes it. | [Approval and revision rules](../personal_agent/store.py) |
| [Check progress](https://jovenqvq.github.io/personalized-agent/#planning) | A prepared checklist makes the next unfinished step observable. | [Tool execution](../personal_agent/tools.py) and [host response](../personal_agent/runtime.py) |
| [Answer a quiz](https://jovenqvq.github.io/personalized-agent/#labs) | The counter tracks questions answered, including incorrect predictions. | [Canonical course](../labs/course.py) and [website catalog](../site/lessons.js) |

## Maintain the site

Edit the [site directory](../site) on the main branch. The page uses relative assets, the standard browser APIs and a local script for its illustration. No package manager or build step is needed. Changes to course questions should update both the canonical course and the catalog.

The [catalog check](../tests/test_site_lessons.py) compares all questions, options, correct answers, feedback, source paths and lesson links. It is part of the offline unit suite. The optional [browser check](../checks/site.py) uses Playwright and Chromium with an intercepted origin. It compares the scheduling trace to Python, checks edits and revocation, and covers navigation and reset behavior at two viewport widths.

```sh
python3 -B -m unittest discover -s tests -p 'test_site_lessons.py'
python3 -m checks.site
```

## Publish a reviewed revision

GitHub Pages serves the root of the separate `gh-pages` branch. Commit the intended source to `main` first. Inspect the exact files to be published and keep private materials outside `site/`. Publish only the committed subtree and retain the existing Pages history.

```sh
git fetch origin gh-pages
git diff --stat origin/gh-pages HEAD:site
git ls-tree -r --name-only HEAD:site
pages=$(git commit-tree HEAD:site -p origin/gh-pages -m "Publish site from $(git rev-parse --short HEAD)")
git push origin "${pages}:refs/heads/gh-pages"
```

Check the Pages deployment in GitHub Actions and open the public link. A successful deployment confirms publication. Browser behavior and Python correctness have separate checks.
