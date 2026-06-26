// create-feature — scaffolds a conforming feature module so new features are
// born native (the AI-developer mandate: codegen over conventions-as-prose).
// Usage: npm run create-feature <kebab-name>
import { mkdirSync, writeFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { execSync } from 'node:child_process';

const name = process.argv[2];
if (!name || !/^[a-z][a-z0-9-]*$/.test(name)) {
	console.error('Usage: npm run create-feature <kebab-name>');
	process.exit(1);
}

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');
const dir = join(root, 'src', 'lib', 'features', name);
if (existsSync(dir)) {
	console.error(`Feature "${name}" already exists at src/lib/features/${name}`);
	process.exit(1);
}

const title = name.split('-').map((w) => w[0].toUpperCase() + w.slice(1)).join(' ');

mkdirSync(join(dir, 'components'), { recursive: true });

writeFileSync(
	join(dir, 'manifest.ts'),
	`import { defineFeature } from '$lib/features/types';

export default defineFeature({
	id: '${name}',
	title: '${title}',
	nav: [],
	commands: [],
	entities: [],
	homeWidgets: [],
	aiTools: []
});
`
);

writeFileSync(
	join(dir, 'index.ts'),
	`// ${title} feature barrel. Re-export the feature's public surface here.
export { default as manifest } from './manifest';
`
);

execSync('node scripts/gen-features.mjs', { cwd: root, stdio: 'inherit' });
console.log(`✓ Created src/lib/features/${name}/ (manifest + barrel) and registered it.`);
