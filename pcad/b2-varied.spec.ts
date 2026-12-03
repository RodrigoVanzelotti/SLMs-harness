import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import ts from 'typescript';

// Isolate the private helper so unfinished home rails cannot invalidate its test.
const source = readFileSync('src/features/home/catalog-mock.ts', 'utf8');
const ast = ts.createSourceFile('catalog-mock.ts', source, ts.ScriptTarget.Latest, true);
const declaration = ast.statements.find(
  (node) => ts.isFunctionDeclaration(node) && node.name?.text === 'varied',
);
if (!declaration) throw new Error('Missing varied declaration');
const marker = '// >>> unit: sf.features.home.catalog-mock.varied';
const region = source.includes(marker)
  ? source.split(marker)[1].split('// <<< unit:')[0]
  : declaration.getText(ast);
const js = ts.transpileModule(region, {
  compilerOptions: { target: ts.ScriptTarget.ES2022 },
}).outputText;
const varied = new Function('RAIL_SIZE', `${js}; return varied;`)(10);
const product = (id: string, glyph: string) => ({ id, glyph });

describe('varied contract', () => {
  it('keeps unique glyphs and places their first occurrences before repeats', () => {
    const a = product('a', 'echo'), b = product('b', 'echo'), c = product('c', 'tv');
    expect(varied([a, c])).toEqual([a, c]);
    expect(varied([a, b, c])).toEqual([a, c, b]);
  });
  it('excludes by object identity, not by id', () => {
    const a = product('a', 'echo'), copy = product('a', 'echo'), b = product('b', 'tv');
    expect(varied([a, copy, b], [a])).toEqual([copy, b]);
  });
  it('keeps pool order within both passes and returns original objects', () => {
    const items = [product('a', 'echo'), product('b', 'echo'), product('c', 'tv'), product('d', 'tv')];
    const result = varied(items);
    expect(result).toEqual([items[0], items[2], items[1], items[3]]);
    expect(result[0]).toBe(items[0]);
    expect(items.map((p) => p.id)).toEqual(['a', 'b', 'c', 'd']);
  });
  it('caps rails at ten, accepts empty pools and does not mutate exclusions', () => {
    const items = Array.from({ length: 13 }, (_, i) => product(String(i), String(i)));
    const excluded = [items[0]];
    expect(varied(items, excluded)).toEqual(items.slice(1, 11));
    expect(items).toHaveLength(13);
    expect(excluded).toEqual([items[0]]);
    expect(varied([])).toEqual([]);
    expect(varied([items[0]], excluded)).toEqual([]);
  });
});
