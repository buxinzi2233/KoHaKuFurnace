<script setup lang="ts">
import { computed, useId } from 'vue'
import type { LangCode } from '@/i18n/loader'
import type { DiagramId } from '@/utils/guidebook'

const props = defineProps<{ id: DiagramId; lang: LangCode }>()
const titleId = useId()
const descriptionId = useId()
const labels = {
  en: {
    'queue-pipeline': 'anima_daemon runs eligible jobs in FIFO order overnight.',
    queue: [
      { state: 'Running', detail: 'GPU', action: 'Release VRAM' },
      { state: 'Queued', detail: 'Frozen snapshot', action: 'Preprocess / Cache → Train' },
      { state: 'Scheduled', detail: '23:30', action: '' },
    ],
    'anima-pipeline': 'From selected images to an Anima adapter',
    'moss-vs-anima': 'Each model line needs its own text and latent caches',
    'web-arch': 'Requests go to the server. Job updates stream back to the browser.',
    stages: ['Curate', 'Preprocess', 'Train', 'Evaluate'],
    data: ['Export', 'VAE + TE', 'LoRA', 'Samples'],
    padding: ['Pad to maximum', 'Natural length', 'Natural length'],
    roles: ['Browser', 'Web server', 'Job queue', 'Curation', 'GPU worker'],
  },
  cn: {
    'queue-pipeline': 'anima_daemon 按 FIFO 顺序通宵执行已到时的任务',
    queue: [
      { state: '运行中', detail: 'GPU', action: '释放显存' },
      { state: '排队中', detail: '已冻结配置快照', action: '预处理 / 缓存 → 训练' },
      { state: '定时启动', detail: '23:30', action: '' },
    ],
    'anima-pipeline': '从筛选图片到训练 Anima 适配器',
    'moss-vs-anima': '三条模型线分别生成各自独立的文本缓存与潜变量缓存',
    'web-arch': '浏览器发送请求，服务器持续回传任务进度',
    stages: ['整理数据', '预处理', '训练', '评估'],
    data: ['导出', 'VAE + TE', 'LoRA', '样图'],
    padding: ['补齐到最大长度', '保留实际长度', '保留实际长度'],
    roles: ['浏览器', 'Web 服务', '任务队列', '数据整理', 'GPU 执行进程'],
  },
  ja: {
    'queue-pipeline': 'anima_daemon が夜間も開始可能なジョブを FIFO 順に処理します',
    queue: [
      { state: '実行中', detail: 'GPU', action: 'VRAM を解放' },
      { state: '待機中', detail: '設定を保存済み', action: '前処理 / キャッシュ → 学習' },
      { state: '予約済み', detail: '23:30', action: '' },
    ],
    'anima-pipeline': '画像の選別から Anima アダプターの評価まで',
    'moss-vs-anima': 'テキストと潜在表現のキャッシュは 3 つのモデルごとに作成します',
    'web-arch': 'ブラウザーがリクエストを送り、サーバーがジョブの進捗を返します',
    stages: ['画像の整理', '前処理', '学習', '評価'],
    data: ['書き出し', 'VAE + TE', 'LoRA', 'サンプル'],
    padding: ['最大長まで埋める', '実際の長さ', '実際の長さ'],
    roles: ['ブラウザー', 'Web サーバー', 'ジョブキュー', 'データ整理', 'GPU 処理'],
  },
  ko: {
    'queue-pipeline': 'anima_daemon이 밤새 시작 가능한 작업을 FIFO 순서로 실행합니다',
    queue: [
      { state: '실행 중', detail: 'GPU', action: 'VRAM 반환' },
      { state: '대기 중', detail: '설정 스냅샷 고정', action: '전처리 / 캐시 → 학습' },
      { state: '예약', detail: '23:30', action: '' },
    ],
    'anima-pipeline': '이미지 선별부터 Anima 어댑터 평가까지',
    'moss-vs-anima': '세 모델 라인 모두 텍스트 캐시와 잠재 표현 캐시를 따로 만듭니다',
    'web-arch': '브라우저가 요청을 보내면 서버가 작업 진행 상황을 실시간으로 전송합니다',
    stages: ['데이터 정리', '전처리', '학습', '평가'],
    data: ['내보내기', 'VAE + TE', 'LoRA', '샘플'],
    padding: ['최대 길이로 패딩', '실제 길이 유지', '실제 길이 유지'],
    roles: ['브라우저', '웹 서버', '작업 대기열', '데이터 정리', 'GPU 작업자'],
  },
}
const words = computed(() => labels[props.lang])
const gems = ['var(--kg-iolite)', 'var(--kg-amber)', 'var(--kg-sage)', 'var(--kg-aqua)', 'var(--kg-coral)']
const queueNodes = [
  { x: 106, width: 172, color: 'var(--kg-aquamarine)' },
  { x: 410, width: 312, color: 'var(--kg-iolite)' },
  { x: 714, width: 172, color: 'var(--kg-amber)' },
]
const layers = ['Vue 3.5 + Pinia', 'aiohttp', 'anima_daemon', 'anime_tools', 'PyTorch']
const height = computed(() => ({ 'anima-pipeline': 156, 'moss-vs-anima': 326, 'web-arch': 276, 'queue-pipeline': 202 })[props.id])
const modelRows = [
  { name: 'Anima', tokens: 8, color: 'var(--kg-iolite)', shape: '5D', detail: 'B × C × 1 × H × W' },
  { name: 'MOSS', tokens: 4, color: 'var(--kg-aqua)', shape: '4D', detail: 'B × 128 × H/16 × W/16' },
  { name: 'Qwen', tokens: 5, color: 'var(--kg-sapphire)', shape: '2D', detail: 'T × 64 (stride 32)' },
]
</script>

<template>
  <figure class="wb-guide-diagram">
    <div class="drawing">
      <svg :viewBox="'0 0 820 ' + height" role="img" :aria-labelledby="titleId"
        :aria-describedby="id === 'queue-pipeline' ? descriptionId : undefined" text-anchor="middle">
        <title :id="titleId">{{ words[id] }}</title>
        <desc v-if="id === 'queue-pipeline'" :id="descriptionId">
          {{ words.queue.map(job => [job.state, job.detail, job.action].filter(Boolean).join(', ')).join(' → ') }}
        </desc>
        <g v-if="id === 'anima-pipeline'">
          <g v-for="(step, i) in words.stages" :key="step" :transform="'translate(' + (20 + i * 204) + ' 22)'">
            <rect class="panel" width="168" height="112" rx="10" />
            <rect x="60" y="14" width="48" height="5" rx="2.5" :fill="gems[i]" />
            <text x="84" y="55">{{ step }}</text>
            <text class="detail" x="84" y="85">{{ words.data[i] }}</text>
            <path v-if="i < 3" d="M176 56h20m-7-7 7 7-7 7" />
          </g>
        </g>
        <g v-else-if="id === 'moss-vs-anima'">
          <g v-for="(row, i) in modelRows" :key="row.name" :transform="'translate(20 ' + (16 + 102 * i) + ')'">
            <rect class="panel" width="780" height="90" rx="10" />
            <text x="72" y="52">{{ row.name }}</text>
            <rect v-for="n in row.tokens" :key="n" :x="150 + 26 * n" y="18" width="20" height="20"
              rx="4" :fill="i === 0 && n > 4 ? gems[1] : row.color" />
            <text class="detail" x="277" y="69">{{ words.padding[i] }}</text>
            <path d="M414 45h50m-7-7 7 7-7 7" />
            <text x="620" y="39">{{ row.shape }}</text>
            <text class="detail" x="620" y="68">{{ row.detail }}</text>
          </g>
        </g>
        <g v-else-if="id === 'queue-pipeline'">
          <text class="detail" x="410" y="28">anima_daemon (FIFO)</text>
          <path d="M200 115h44m-7-7 7 7-7 7M576 115h44m-7-7 7 7-7 7" />
          <g v-for="(job, i) in words.queue" :key="job.state"
            :transform="'translate(' + queueNodes[i].x + ' 46)'">
            <rect class="panel" :x="-queueNodes[i].width / 2" :width="queueNodes[i].width" height="140" rx="10" />
            <circle cy="18" r="5" :fill="queueNodes[i].color" />
            <text y="53">{{ i + 1 }}. {{ job.state }}</text>
            <text class="detail" y="85">{{ job.detail }}</text>
            <text v-if="job.action" class="detail" y="116">{{ job.action }}</text>
          </g>
        </g>
        <g v-else>
          <path d="M221 58h74m-7-7 7 7-7 7M295 80h-74m7-7-7 7 7 7M523 69h74m-7-7 7 7-7 7M410 121v47m-7-7 7 7 7-7M702 121v47m-7-7 7 7 7-7" />
          <text class="detail" x="258" y="43">REST</text>
          <text class="detail" x="258" y="108">SSE</text>
          <g v-for="(layer, i) in layers" :key="layer"
            :transform="'translate(' + [20, 312, 604, 312, 604][i] + ' ' + (i < 3 ? 24 : 178) + ')'">
            <rect class="panel" width="196" height="90" rx="10" />
            <rect x="0" y="18" width="5" height="54" rx="2.5" :fill="gems[i]" />
            <text class="detail" x="98" y="32">{{ words.roles[i] }}</text>
            <text x="98" y="64">{{ layer }}</text>
          </g>
        </g>
      </svg>
    </div>
    <figcaption>{{ words[id] }}</figcaption>
  </figure>
</template>

<style scoped>
.drawing {
  --kg-surface: var(--kg-canvas);
  --kg-ink: var(--kg-text);
  --kg-aqua: var(--kg-aquamarine);
  background: var(--kg-surface);
  overflow-x: auto;
}
svg { display: block; width: 100%; min-width: 580px; }
.panel { fill: var(--kg-card); stroke: var(--kg-line); stroke-width: 1.5; }
path { fill: none; stroke: var(--kg-muted); stroke-width: 2; stroke-linecap: round; }
text { fill: var(--kg-ink); font-size: var(--kg-fs-h2); font-weight: 600; }
.detail { fill: var(--kg-muted); font-size: var(--kg-fs-title); font-weight: 400; }
</style>
