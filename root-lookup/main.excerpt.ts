const PROJECT_MARKERS = ['package.json', 'requirements.txt', 'Cargo.toml', 'go.mod'];

/** Directories from `start` up to (excluding) the filesystem root. */
function* ancestors(start: string): Generator<string> {
  let currentPath = resolvePath(start);
  const root = path.parse(currentPath).root;
  while (currentPath !== root) {
    yield currentPath;
    currentPath = path.dirname(currentPath);
  }
}

/**
 * Find the project root for a command run from `startPath`.
 *
 * An existing `.dev-env.yml` anywhere up the tree wins, so in a monorepo a sub-package's own
 * `package.json` does not hide the repo-level config. Only when no config exists in any ancestor
 * does the nearest project marker (package.json, requirements.txt, ...) decide, which is where
 * `envkit init` will create one.
 */
export async function findProjectRoot(startPath: string = process.cwd()): Promise<string> {
  for (const dir of ancestors(startPath)) {
    if (await fileExists(path.join(dir, '.dev-env.yml'))) {
      return dir;
    }
  }

  for (const dir of ancestors(startPath)) {
    for (const marker of PROJECT_MARKERS) {
      if (await fileExists(path.join(dir, marker))) {
        return dir;
      }
    }
  }

  return process.cwd();
}
