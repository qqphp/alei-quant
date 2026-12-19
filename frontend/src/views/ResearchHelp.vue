<template>
  <article class="research-help">
    <section class="panel">
      <div class="panel-title"><h2>回测工作区 · 检查一次策略运行</h2></div>
      <div class="guide">
        <p>选择策略版本、证券池和回测区间，设置初始资金、交易费用及参数，运行一次回测。</p>
        <p>先核对买卖时间和成交记录是否符合策略逻辑，再看总收益和最大回撤。最大回撤衡量净值从前期高点跌到随后低点的最大跌幅。</p>
      </div>
    </section>
    <section class="panel">
      <div class="panel-title"><h2>历史与对比 · 比较已有结果</h2></div>
      <div class="guide">
        <p>页签旁的数字是回测运行总数。点「查看」打开单次报告，或勾选至少两条已完成的记录，点「对比净值」叠加曲线。</p>
        <p>比较参数时，保持日期、证券池、资金、费用、基准及数据和引擎版本一致。若页面提示条件不同，不能把收益差异直接归因于参数。</p>
      </div>
    </section>
    <section class="panel study-guide">
      <div class="panel-title"><h2>分段参数研究 · 换一段行情，参数还有效吗？</h2></div>
      <div class="guide">
        <p>一组参数可能恰好适合某段历史，换个时期表现就明显变差，这叫过拟合。把时间分成三段，最后一段留到选定参数后再看。</p>
        <div class="stages">
          <section>
            <h3>01　训练</h3>
            <p>例如 2024 年。逐组回测候选参数，观察收益和回撤。这里的训练指批量回测。</p>
          </section>
          <section>
            <h3>02　验证</h3>
            <p>例如 2025 年。用相同参数再跑一遍，比较每组在两段中的表现，再手动选定一组。</p>
          </section>
          <section>
            <h3>03　样本外</h3>
            <p>例如 2026 年已有数据的区间。只运行已锁定的一组，检验它在未参与选参的行情中表现如何。</p>
          </section>
        </div>
        <h3>如何创建研究</h3>
        <ol>
          <li>在「研究配置」中选好模型和证券池，展开「创建一项参数研究」。三个区间从 2023 年起按时间顺序设置，不能重叠。每段从相同初始资金开始，不继承持仓。</li>
          <li>点「填入当前模型参数」，在 JSON 数组中填写 1–20 组不同的参数。点「创建训练与验证任务」，等待所有结果完成。</li>
          <li>查看各组报告，在选定的验证结果旁点「锁定此组并运行样本外」。显示「已锁定候选 1」表示选中了列表中的第一组，并不代表收益排名第一。同一研究锁定后不能换组。</li>
        </ol>
        <p class="form-note">例如，5 组参数会产生 5 次训练、5 次验证和 1 次样本外回测，共 11 次。如果已经根据最后一段的结果调整过参数，再用这段数据就无法独立检验新参数。历史表现也不能保证未来收益。</p>
      </div>
    </section>
  </article>
</template>

<style scoped>
.research-help,
.stages {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--gap);
}
.study-guide {
  grid-column: 1 / -1;
}
.guide {
  display: grid;
  gap: 12px;
  padding: 16px;
  line-height: 1.8;
  color: var(--label);
}
.stages {
  grid-template-columns: repeat(3, 1fr);
}
.stages section {
  background: var(--surface);
  border-radius: 6px;
  padding: 12px 16px;
}
.stages h3 {
  color: var(--blue);
  margin-bottom: 4px;
}
ol {
  margin: 0;
  padding-left: 1.5em;
}
li + li {
  margin-top: 6px;
}
@media (max-width: 800px) {
  .research-help,
  .stages {
    grid-template-columns: 1fr;
  }
}
</style>
