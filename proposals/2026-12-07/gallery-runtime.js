
    (() => {
      const root = document.getElementById('sg-stalingrad-proposals-1207');
      const data = JSON.parse(root.querySelector('#sg-proposal-data').textContent);
      const select = root.querySelector('#sg-proposal-select');
      const definitions = root.querySelector('#sg-proposal-definitions');
      const content = root.querySelector('#sg-proposal-content');
      const title = root.querySelector('#sg-proposal-title');
      const desc = root.querySelector('#sg-proposal-desc');
      const caption = root.querySelector('#sg-proposal-caption');
      const names = ['Islands in the loops', 'A canal strand', 'The city at the edges', 'Stone metamorphosis', 'Three views, one Rotonde', 'Original braid'];
      const captions = [
        'Rotonde and fountain in the upper-left loop; a grove in the opposite return.',
        'One circuit becomes water, with stepped quays and a boat replacing its metro.',
        'Architecture, trees and the basin occupy the broad paper margins.',
        'The upper return changes from an iron truss into a stone arcade and colonnade.',
        'Roof plan, fronton and cut cylinder form three fragments of the same building.',
        'The original three-metro composition.'
      ];
      function render(index) {
        const value = Number.isInteger(index) && index >= 0 && index <= 5 ? index : 0;
        const refs = value === 5 ? ['route-1', 'route-2', 'route-3', 'frame'] : data.variants[value][2];
        select.value = String(value);
        content.innerHTML = refs.map(id => `<use href="#sg-study-${id}"></use>`).join('');
        title.textContent = names[value];
        desc.textContent = captions[value];
        caption.textContent = captions[value];
      }
      const state = window.openai?.widgetState;
      render(Number(state?.modelContent?.proposal ?? 0));
      select.addEventListener('change', () => {
        const index = Number(select.value);
        render(index);
        window.openai?.setWidgetState({modelContent: {proposal: index, title: names[index]}, privateContent: null}).catch(() => {});
      });
      window.addEventListener('openai:set_globals', event => {
        const saved = event.detail?.globals?.widgetState;
        if (saved?.modelContent?.proposal != null) render(Number(saved.modelContent.proposal));
      });
    })();
