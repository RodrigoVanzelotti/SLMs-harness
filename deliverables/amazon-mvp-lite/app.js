(() => {
  const catalog = window.DEMO_CATALOG;
  const storageKey = 'amazon-mvp-lite-cart-v1';
  const money = window.formatBRL;
  const $ = (selector) => document.querySelector(selector);
  const grid = $('#product-grid');
  const cartLines = $('#cart-lines');
  const searchInput = $('#search-input');
  const filters = $('#category-filters');
  const dialog = $('#checkout-dialog');
  let activeCategory = 'Todos';
  let cart = readCart();

  function assertCatalog() {
    const ids = new Set();
    for (const product of catalog) {
      if (!product.id || ids.has(product.id) || !Number.isSafeInteger(product.priceMinor) || product.priceMinor < 0) {
        throw new Error('Catálogo demonstrativo inválido.');
      }
      ids.add(product.id);
    }
  }

  function readCart() {
    try {
      const stored = JSON.parse(localStorage.getItem(storageKey) || '{}');
      return Object.fromEntries(Object.entries(stored).filter(([id, quantity]) =>
        catalog.some((product) => product.id === id) && Number.isSafeInteger(quantity) && quantity > 0 && quantity <= 99));
    } catch {
      return {};
    }
  }

  function saveCart() {
    try { localStorage.setItem(storageKey, JSON.stringify(cart)); } catch { /* A sacola continua ativa nesta aba. */ }
  }

  function announce(message) {
    $('#announcer').textContent = message;
  }

  function categories() {
    const values = ['Todos', ...new Set(catalog.map((product) => product.category))];
    filters.replaceChildren(...values.map((category) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = `filter-button${activeCategory === category ? ' is-active' : ''}`;
      button.textContent = category;
      button.setAttribute('aria-pressed', String(activeCategory === category));
      button.addEventListener('click', () => { activeCategory = category; categories(); products(); });
      return button;
    }));
  }

  function productCard(product) {
    const article = document.createElement('article');
    article.className = 'product-card';

    const imageWrap = document.createElement('div');
    imageWrap.className = 'product-image';
    const image = document.createElement('img');
    image.src = product.image;
    image.alt = product.alt;
    image.loading = 'lazy';
    imageWrap.append(image);

    const body = document.createElement('div');
    body.className = 'product-body';
    const category = document.createElement('p');
    category.className = 'product-category';
    category.textContent = `${product.category} · ${product.note}`;
    const name = document.createElement('h3');
    name.textContent = product.name;
    const price = document.createElement('p');
    price.className = 'product-price';
    price.textContent = money(product.priceMinor / 100);
    const add = document.createElement('button');
    add.type = 'button';
    add.className = 'add-button';
    add.dataset.add = product.id;
    add.textContent = 'Adicionar à sacola';
    body.append(category, name, price, add);
    article.append(imageWrap, body);
    return article;
  }

  function products() {
    const query = searchInput.value.trim().toLocaleLowerCase('pt-BR');
    const visible = catalog.filter((product) => {
      const matchesCategory = activeCategory === 'Todos' || product.category === activeCategory;
      const matchesQuery = `${product.name} ${product.category} ${product.note}`.toLocaleLowerCase('pt-BR').includes(query);
      return matchesCategory && matchesQuery;
    });
    grid.replaceChildren(...visible.map(productCard));
    $('#result-count').textContent = `${visible.length} ${visible.length === 1 ? 'produto' : 'produtos'}`;
    $('#empty-results').hidden = visible.length > 0;
  }

  function cartItem(product, quantity) {
    const line = document.createElement('div');
    line.className = 'cart-line';
    const image = document.createElement('img');
    image.src = product.image;
    image.alt = '';
    image.width = 56;
    image.height = 56;
    const details = document.createElement('div');
    details.className = 'cart-line-details';
    const name = document.createElement('p');
    name.textContent = product.name;
    const price = document.createElement('strong');
    price.textContent = money(product.priceMinor / 100);
    const controls = document.createElement('div');
    controls.className = 'quantity-controls';
    const decrease = document.createElement('button');
    decrease.type = 'button'; decrease.dataset.change = '-1'; decrease.dataset.id = product.id;
    decrease.setAttribute('aria-label', `Diminuir quantidade de ${product.name}`); decrease.textContent = '−';
    const count = document.createElement('span'); count.textContent = quantity; count.setAttribute('aria-label', `Quantidade ${quantity}`);
    const increase = document.createElement('button');
    increase.type = 'button'; increase.dataset.change = '1'; increase.dataset.id = product.id;
    increase.setAttribute('aria-label', `Aumentar quantidade de ${product.name}`); increase.textContent = '+';
    controls.append(decrease, count, increase);
    details.append(name, price, controls);
    const remove = document.createElement('button');
    remove.type = 'button'; remove.className = 'remove-button'; remove.dataset.remove = product.id;
    remove.setAttribute('aria-label', `Remover ${product.name} da sacola`); remove.textContent = 'Remover';
    line.append(image, details, remove);
    return line;
  }

  function renderCart() {
    const entries = Object.entries(cart).filter(([, quantity]) => quantity > 0);
    const count = entries.reduce((sum, [, quantity]) => sum + quantity, 0);
    const subtotal = entries.reduce((sum, [id, quantity]) => {
      const product = catalog.find((item) => item.id === id);
      return sum + (product ? product.priceMinor * quantity : 0);
    }, 0);
    cartLines.replaceChildren(...entries.map(([id, quantity]) => cartItem(catalog.find((item) => item.id === id), quantity)));
    $('#cart-count').textContent = count;
    $('#cart-panel-count').textContent = `${count} ${count === 1 ? 'item' : 'itens'}`;
    $('#cart-subtotal').textContent = money(subtotal / 100);
    $('#cart-empty').hidden = count > 0;
    $('#checkout-button').disabled = count === 0;
    saveCart();
  }

  function openCheckout() {
    const count = Object.values(cart).reduce((sum, quantity) => sum + quantity, 0);
    const total = Object.entries(cart).reduce((sum, [id, quantity]) => {
      return sum + catalog.find((product) => product.id === id).priceMinor * quantity;
    }, 0);
    $('#checkout-step').hidden = false;
    $('#order-success').hidden = true;
    $('#dialog-summary').textContent = `${count} ${count === 1 ? 'item' : 'itens'} · ${money(total / 100)}. Valores apenas demonstrativos.`;
    dialog.showModal();
  }

  assertCatalog();
  categories();
  products();
  renderCart();

  $('#search-form').addEventListener('submit', (event) => event.preventDefault());
  searchInput.addEventListener('input', products);
  grid.addEventListener('click', (event) => {
    const button = event.target.closest('[data-add]');
    if (!button) return;
    const product = catalog.find((item) => item.id === button.dataset.add);
    cart[product.id] = Math.min(99, (cart[product.id] || 0) + 1);
    renderCart();
    announce(`${product.name} adicionado à sacola.`);
  });
  cartLines.addEventListener('click', (event) => {
    const remove = event.target.closest('[data-remove]');
    if (remove) {
      delete cart[remove.dataset.remove];
      renderCart();
      announce('Produto removido da sacola.');
      return;
    }
    const change = event.target.closest('[data-change]');
    if (!change) return;
    const id = change.dataset.id;
    cart[id] = Math.max(0, Math.min(99, (cart[id] || 0) + Number(change.dataset.change)));
    if (!cart[id]) delete cart[id];
    renderCart();
    announce('Quantidade atualizada.');
  });

  $('#checkout-button').addEventListener('click', openCheckout);
  $('#confirm-order').addEventListener('click', () => {
    const orderNumber = `DEMO-${String(Date.now()).slice(-6)}`;
    cart = {};
    renderCart();
    $('#checkout-step').hidden = true;
    $('#order-success').hidden = false;
    $('#success-copy').textContent = `Pedido ${orderNumber} foi simulado. Nenhuma cobrança ou envio foi realizado.`;
    $('#success-close').focus();
  });
  $('#dialog-close').addEventListener('click', () => dialog.close());
  $('#keep-shopping').addEventListener('click', () => dialog.close());
  $('#success-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => $('#checkout-button').focus());
})();
