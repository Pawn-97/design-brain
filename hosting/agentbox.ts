import { defineConfig } from '@zoom/agentbox-cli';

export default defineConfig({
  // AgentBox project config.
  // Edit `slug` to rename your function; `main` to move its entrypoint.
  // Docs: https://agentbox.zoomdev.us
  team: 'rickon-kong',
  functions: [
    {
      name: 'zoom-design-brain',
      slug: 'zoom-design-brain',
      main: 'functions/zoom-design-brain/index.ts',
      bundle: 'source',
      dir: 'functions/zoom-design-brain',
    },
  ],
});
