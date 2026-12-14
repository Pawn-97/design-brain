// Pure SVG layout for Requirement map. No workspace reads, browser or CLI.
import {
  compileDataflow, compileLifecycle, compileTimeline, compileTree, compileWorkflow,
  localeDiagnostics, registerLocale, renderSequence, validateCrossCollectionContracts,
  validateEngineeringProfile, validateSchema, withIsolatedDiagnosticRecording, withScopedLocale,
} from './vendor/archify/engine.mjs';

const renderers = {
  workflow(diagram, options) {
    const result = compileWorkflow({ workflow: diagram, ...options });
    if (!result.ok) {
      const error = new Error(result.error || 'Workflow layout failed');
      error.archifyDiagnostics = result.diagnostics;
      throw error;
    }
    return result.svg;
  },
  dataflow: (dataflow, options) => compileDataflow({ dataflow, ...options }),
  lifecycle: (diagram, options) => compileLifecycle(diagram, options).renderSvg(),
  tree: (diagram, options) => compileTree(diagram, options).renderSvg(),
  timeline: (diagram, options) => compileTimeline(diagram, options).renderSvg(),
  sequence: renderSequence,
};

export const figureTypes = Object.freeze(Object.keys(renderers));

// External assets and links belong to the map's own source/preview controls.
// The upstream CLI's remote marks, repository and drilldown paths stay off.
function checkLocal(value) {
  if (!value || typeof value !== 'object') return;
  for (const [key, child] of Object.entries(value)) {
    if (['brand', 'href', 'drilldowns', 'parentHref', 'repository', 'sources'].includes(key)) {
      throw new Error('Unsupported external reference in map figure: ' + key);
    }
    checkLocal(child);
  }
}

/**
 * Input is one native Archify diagram. The caller supplies the document locale
 * and already localized content. Output is an SVG fragment for the map template.
 * No diagram can override the output path or invoke HTML delivery.
 */
export function renderMapFigure(input, { locale = input?.meta?.locale ?? 'en' } = {}) {
  const type = input?.diagram_type;
  if (!figureTypes.includes(type)) throw new Error('Unsupported map figure: ' + type);
  const diagram = structuredClone(input);
  diagram.meta = { ...diagram.meta, output: 'requirement-map.html', locale };
  checkLocal(diagram);
  const diagnostics = [];
  return withIsolatedDiagnosticRecording(() => withScopedLocale(locale, () => {
    validateSchema(type, diagram);
    validateCrossCollectionContracts(type, diagram);
    validateEngineeringProfile(type, diagram);
    registerLocale(locale, diagram.meta.translations);
    diagnostics.push(...localeDiagnostics(type, diagram.meta));
    const svg = renderers[type](diagram, {
      qualityProfile: diagram.meta.quality_profile,
      discoverFixes: false,
    });
    return { svg, diagnostics };
  }), { capture: true, diagnostics });
}
