export async function findProjectRoot(startPath: string = process.cwd()): Promise<string> {
  let currentPath = resolvePath(startPath);
  const root = path.parse(currentPath).root;

  while (currentPath !== root) {
    const configPath = path.join(currentPath, '.dev-env.yml');
    
    if (await fileExists(configPath)) {
      return currentPath;
    }

    const markers = ['package.json', 'requirements.txt', 'Cargo.toml', 'go.mod'];
    for (const marker of markers) {
      const markerPath = path.join(currentPath, marker);
      if (await fileExists(markerPath)) {
        return currentPath;
      }
    }

    currentPath = path.dirname(currentPath);
  }

  return process.cwd();
}
