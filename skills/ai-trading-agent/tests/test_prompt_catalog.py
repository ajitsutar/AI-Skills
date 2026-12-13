"""Check that readers can navigate each level and copy every maintained prompt."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from release_docs import check_level_order, load_catalog, render


class PromptCatalogTests(unittest.TestCase):
    def test_render_keeps_each_prompt_and_topic_in_its_level(self):
        catalog = load_catalog(ROOT)
        markdown = render(catalog)
        levels = ['Beginner', 'Intermediate', 'Advanced']
        starts = [markdown.index('\n## ' + level + '\n') for level in levels]
        self.assertEqual(starts, sorted(starts))
        for level, start, end in zip(levels, starts, starts[1:] + [len(markdown)]):
            segment = markdown[start:end]
            topics = [s for s in catalog['sections'] if s['level'] == level]
            self.assertTrue(topics)
            self.assertIn(f'[{level}](#{level.lower()})', markdown[:starts[0]])
            prompts = []
            for section in topics:
                anchor = 'topic-' + section['id']
                self.assertIn(f'[{section["title"]}](#{anchor})', segment)
                self.assertEqual(segment.count(f'<a name="{anchor}"></a>'), 1)
                prompts.extend('> ' + example['prompt'] for example in section['prompts'])
            self.assertEqual([line for line in segment.splitlines() if line.startswith('> ')], prompts)

    def test_missing_misspelled_and_interleaved_levels_fail(self):
        for levels in [('Beginner', 'Advanced'), ('Beginner', 'Intermediate', 'Advanced', 'Intermediate'),
                       ('Beginner', 'advanced', 'Intermediate'), ('Beginner', None, 'Advanced')]:
            with self.subTest(levels=levels), self.assertRaises(ValueError):
                check_level_order([{'level': level} for level in levels])

    def test_previous_catalogs_still_render_without_level_metadata(self):
        catalog = {'schema_version': 1, 'title': 'Examples', 'sections': [
            {'id': 'sample', 'title': 'One topic', 'audience': 'Investors',
             'guides': ['README.md'], 'prompts': [{'title': 'An example', 'prompt': 'Compare these two fees.'}]}]}
        output = render(catalog)
        self.assertIn('[One topic](#one-topic)', output)
        self.assertIn('> Compare these two fees.', output)
