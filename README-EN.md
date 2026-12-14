# Agentic AI Term Project Submission Guide (Students)

**English** | [한국어](README-KR.md)

A **folder for each student, named by Student ID**, already exists in this repository. Upload your term project's **source code, slides (.pptx, .pdf), documentation, executables and other files** to your folder.

👉 **For the upload steps, see [HowToUpload-EN.md](HowToUpload-EN.md).**

## At a glance

- Your folder: **`students/<your-student-id>/`**
- There is no registration step. **The GitHub account that first uploads to your Student ID folder automatically becomes its owner.**
- Upload in either of two ways: **drag and drop in the web browser**, or **git push**. No pull request is needed.
- You can **upload again to update** your work as often as you like before the deadline.
- You can **download other students' folders** selectively, but you cannot change them. Changes are reverted automatically.

## Your folder

```
students/<student-id>/
├── README-EN.md / README-KR.md   ← one-page project summary (overview, quick start, what is in each folder)
├── src/                          ← source code
├── presentation/                 ← slides as .pptx and .pdf
├── docs/                         ← documentation (.md): features, architecture, build, run, references
├── execution_files/              ← executables (build output)
└── others/                       ← other files (archives, sample data, etc.)
```

| Folder | What to upload | Required? |
|---|---|---|
| `src/` | All source code, a dependency list such as `requirements.txt` or `package.json`, and `.env.example` | **Required** |
| `presentation/` | Slides `<student-id>_final.pptx` and `<student-id>_final.pdf` (use `_proposal` or `_midterm` for earlier stages) | **Required** |
| `docs/` | `.md` documents describing the project (see the table below) | **Required** |
| `execution_files/` | Executables that can be run directly | If applicable |
| `others/` | Other files that don't fit the folders above | If applicable |

The `.gitkeep` files only keep empty folders in Git. You may delete them or leave them. Leave any folder you don't use empty.

### `docs/`: documentation (.md)

These file names are recommended. Write in Korean or English, whichever you prefer. If you write both, add `-KR` / `-EN` to the name, like `features-KR.md` and `features-EN.md`.

| File | Contents |
|---|---|
| `docs/features.md` | **Features**: the problem you solve, list of main features, usage scenarios, screenshots |
| `docs/architecture.md` | **Software architecture**: overall diagram, role of each module and file, the flow between agents, tools and LLM calls, data flow |
| `docs/build.md` | **Compile / build**: development environment (OS, language and runtime versions), installing dependencies, build commands, how the files in `execution_files/` are produced |
| `docs/run.md` | **How to run**: required environment variables (names only), run commands, input/output examples, how to run what is in `execution_files/`, known issues |
| `docs/references.md` | **References**: papers, official documentation, open-source projects you used (with their licenses), AI tools you used and how |

- Put images in `docs/images/` and link them from the `.md`, like `![architecture](images/architecture.png)`.
- Keep the `README-EN.md` at the top of your folder to a summary, and link to the `docs/` documents for details.

### `execution_files/`: executables

- Upload build output, for example `.exe`, `.app`, `.jar`, `.apk`, `.whl`, launch scripts (`run.bat`, `run.sh`), or a build output folder such as `dist/`.
- In `docs/run.md`, state which OS and environment each file is for and how to run it. Example: `Windows 11 x64: double-click execution_files/MyAgent.exe`
- **Do not build API keys into executables.** Have the program read them from environment variables or a config file at run time.
- In this folder, files that Git ignores elsewhere (such as `dist/`, `build/`, `*.bin`) are uploaded. `.env` and key files are still never uploaded.

### `others/`: other files

- Upload files that don't fit the folders above, for example archives (`.zip`, `.7z`, `.tar.gz`), sample input data, test results, or raw demo videos.
- **Do not zip your source code.** Put it in `src/` as plain files so it can be read on the web.
- The contents of archives are not checked automatically. Before you compress, make sure no `.env`, API keys or personal information are inside.
- It helps to describe each file in one line in `others/README.md` or in the README at the top of your folder.

## Rules

- **Never upload API keys or passwords.** Do not upload `.env`; list only variable names in `.env.example`.
- Do not upload `venv/`, `node_modules/`, model weights or large data.
- **Keep each file under 50MB** (under 25MB for web uploads). If an executable or archive is larger, put it on Google Drive or similar and add the link to `others/README.md`.
- Upload slides as **both .pptx and .pdf**.
- Run other students' executables **at your own risk**. This is a public repository, and executables are not scanned for viruses.

## Schedule

| Item | Deadline |
|---|---|
| Proposal | TBD |
| Midterm presentation | TBD |
| Final submission (code + slides) | TBD |

Ask questions on the course board or in this repository's [Issues](https://github.com/cstpeace0191/Agentic_AI-Projects_2026_2/issues) tab.

## Test Results

All 3 unit tests passed successfully after updating the test data to match the current code format.## Test Results

All 3 unit tests passed successfully after updating the test data to match the current code format.

![Test Results](docs/images/test_results.png)