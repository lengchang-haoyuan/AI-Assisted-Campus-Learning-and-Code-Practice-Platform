<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { autocompletion, closeBrackets, closeBracketsKeymap } from '@codemirror/autocomplete'
import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands'
import { python } from '@codemirror/lang-python'
import { java } from '@codemirror/lang-java'
import type { PracticeLanguage } from '@/types/practice'
import { bracketMatching, HighlightStyle, defaultHighlightStyle, indentOnInput, indentUnit, syntaxHighlighting } from '@codemirror/language'
import { Compartment, EditorState, Transaction } from '@codemirror/state'
import { EditorView, highlightActiveLine, highlightActiveLineGutter, keymap, lineNumbers, placeholder } from '@codemirror/view'

const code = defineModel<string>({ required: true })
const props = defineProps<{ disabled: boolean; language?: PracticeLanguage }>()
const emit = defineEmits<{ run: [] }>()
const host = ref<HTMLDivElement>()
const permissions = new Compartment()
let view: EditorView | undefined

const palette: Record<string, string> = {
  '#708': '#d3afff', '#219': '#f5c384', '#164': '#ffcd87', '#a11': '#99dfb7',
  '#00f': '#7edaff', '#940': '#a3b5bb', '#f00': '#ff9999',
}
const darkStyle = HighlightStyle.define(defaultHighlightStyle.specs.map(spec =>
  spec.color ? { ...spec, color: palette[String(spec.color)] ?? '#a0d9ee' } : spec,
))

function editable(disabled: boolean) {
  return [EditorState.readOnly.of(disabled), EditorView.editable.of(!disabled)]
}

onMounted(() => {
  view = new EditorView({
    parent: host.value,
    doc: code.value,
    extensions: [
      permissions.of(editable(props.disabled)),
      EditorView.contentAttributes.of({
        'aria-label': '函数代码 · 最多 12000 字符',
        'aria-multiline': 'true',
        ...(props.language === 'java' ? {} : { 'aria-keyshortcuts': 'Control+Enter Meta+Enter' }),
        spellcheck: 'false',
      }),
      placeholder(props.language === 'java' ? '在这里编写 Java 代码' : '在这里编写 Python 代码'),
      lineNumbers(),
      highlightActiveLine(),
      highlightActiveLineGutter(),
      history(),
      props.language === 'java' ? java() : python(),
      syntaxHighlighting(darkStyle),
      EditorView.theme({
        '&': { backgroundColor: '#14202c', color: '#eef5fc' },
        '.cm-content': { caretColor: '#9ee6c2' },
        '.cm-cursor': { borderLeftColor: '#9ee6c2' },
        '.cm-tooltip': { color: '#192f29' },
      }, { dark: true }),
      indentUnit.of('    '),
      EditorState.tabSize.of(4),
      indentOnInput(),
      bracketMatching(),
      closeBrackets(),
      autocompletion(),
      // 补全菜单也会处理 Escape，仍要让下一个 Tab 能离开编辑器。
      EditorView.domEventObservers({
        keydown(event, editor) {
          if (event.key === 'Escape') editor.setTabFocusMode(2000)
        },
      }),
      keymap.of([
        { key: 'Mod-Enter', run: () => { if (props.language !== 'java') emit('run'); return true } },
        ...closeBracketsKeymap,
        ...defaultKeymap,
        ...historyKeymap,
        indentWithTab,
      ]),
      EditorView.updateListener.of(update => {
        if (update.docChanged) code.value = update.state.doc.toString()
      }),
    ],
  })
  view.focus()
})

watch(() => props.disabled, disabled => {
  view?.dispatch({ effects: permissions.reconfigure(editable(disabled)) })
})

watch(code, value => {
  if (!view || value === view.state.doc.toString()) return
  view.dispatch({
    changes: { from: 0, to: view.state.doc.length, insert: value },
    annotations: Transaction.addToHistory.of(false),
  })
})

onBeforeUnmount(() => view?.destroy())
</script>

<template>
  <div ref="host" class="python-source" />
</template>

<style scoped>
.python-source {
  min-width: 0;
  --line: #314354;
  --canvas: #14202c;
  --muted: #9dafc1;
  --mint-strong: #8edbbc;
  border-top: 1px solid var(--line);
  background: var(--canvas);
  color: var(--ink);
}
.python-source:focus-within { outline: 2px solid var(--mint-strong); outline-offset: 2px; }
.python-source :deep(.cm-editor) {
  height: var(--code-height);
  border-radius: inherit;
  overflow: hidden;
  outline: none;
}
.python-source :deep(.cm-scroller) { font: 15px/1.65 Consolas, monospace; overflow: auto; }
.python-source :deep(.cm-content) { padding-block: 12px; }
.python-source :deep(.cm-line) { padding-inline: 12px; }
.python-source :deep(.cm-gutters) { color: var(--muted); background: var(--canvas); border-color: var(--line); }
.python-source :deep(.cm-activeLine), .python-source :deep(.cm-activeLineGutter) {
  background: color-mix(in srgb, var(--mint-strong) 8%, transparent);
}
.python-source :deep(.cm-placeholder) { color: var(--muted); }
</style>
