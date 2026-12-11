const form = document.querySelector('#office-form');
const points = document.querySelector('#points');
const feedback = document.querySelector('#feedback');
const addButton = document.querySelector('#add-point');
let serial = 0;

function renumber() {
  const cards = [...points.children];
  cards.forEach((card, i) => {
    card.querySelector('.point-number').textContent = i + 1;
    const remove = card.querySelector('.remove-point');
    remove.disabled = cards.length === 1;
    remove.setAttribute('aria-label', `Remover ponto ${i + 1}`);
  });
  document.querySelector('#point-count').textContent = `${cards.length} ${cards.length === 1 ? 'ponto' : 'pontos'}`;
  addButton.disabled = cards.length >= 20;
}

function addPoint() {
  if (points.children.length >= 20) return;
  const card = document.querySelector('#point-template').content.firstElementChild.cloneNode(true);
  const id = `p${++serial}`;
  card.querySelector('[name=point_id]').value = id;
  const location = card.querySelector('textarea');
  location.name = `location_${id}`;
  location.id = location.name;
  card.querySelector('.location-label').htmlFor = location.id;
  const observation = card.querySelector('.vegetation-observation');
  observation.name = `observation_${id}`;
  observation.id = observation.name;
  card.querySelector('.observation-label').htmlFor = observation.id;
  const photo = card.querySelector('[type=file]');
  photo.name = `photo_${id}`;
  photo.id = photo.name;
  card.querySelector('.photo-label').htmlFor = photo.id;
  let selectedPhotos = [];
  let previewUrls = [];
  function refreshPhotos() {
    previewUrls.forEach(url => URL.revokeObjectURL(url));
    previewUrls = [];
    const transfer = new DataTransfer();
    selectedPhotos.forEach(file => transfer.items.add(file));
    photo.files = transfer.files;
    const gallery = card.querySelector('.photo-gallery');
    gallery.replaceChildren();
    selectedPhotos.forEach((file, index) => {
      const item = document.createElement('div');
      const preview = document.createElement('img');
      const url = URL.createObjectURL(file);
      previewUrls.push(url);
      preview.src = url;
      preview.alt = `Foto ${index + 1}: ${file.name}`;
      preview.className = 'photo-preview';
      const name = document.createElement('span');
      name.textContent = `${index + 1}. ${file.name}`;
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.textContent = `Remover foto ${index + 1}`;
      remove.addEventListener('click', () => {
        selectedPhotos.splice(index, 1);
        refreshPhotos();
        photo.focus();
      });
      item.append(preview, name, remove);
      gallery.append(item);
    });
  }
  photo.addEventListener('change', () => {
    for (const file of photo.files) {
      if (!selectedPhotos.some(existing => existing.name === file.name && existing.size === file.size && existing.lastModified === file.lastModified)) selectedPhotos.push(file);
    }
    refreshPhotos();
  });
  card.querySelector('.remove-point').addEventListener('click', () => {
    if (points.children.length === 1) return;
    previewUrls.forEach(url => URL.revokeObjectURL(url));
    card.remove();
    renumber();
    addButton.focus();
  });
  points.append(card);
  renumber();
  return location;
}
addButton.addEventListener('click', () => addPoint()?.focus());
addPoint();
document.querySelector('#model').addEventListener('change', (event) => {
  document.querySelector('#model-note').textContent = 'Solicitação de ' + event.target.selectedOptions[0].dataset.excerpt + '.';
});
function showFeedback(messages, success = false) {
  feedback.replaceChildren();
  feedback.classList.toggle('success', success);
  const list = document.createElement('ul');
  for (const message of messages) {
    const item = document.createElement('li');
    item.textContent = message;
    list.append(item);
  }
  feedback.append(list);
  feedback.hidden = false;
  feedback.focus();
}
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = document.querySelector('#generate');
  if (button.disabled) return;
  feedback.hidden = true;
  const payload = new FormData(form);
  button.disabled = true;
  button.querySelector('span').textContent = 'Gerando documento…';
  try {
    const response = await fetch('/generate', { method: 'POST', body: payload });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      showFeedback(body.errors || ['Não foi possível gerar o documento. Tente novamente.']);
      return;
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `oficio-amma.${payload.get('format')}`;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    showFeedback(['Ofício gerado com sucesso. Confira o documento antes de enviá-lo.'], true);
  } catch {
    showFeedback(['Falha de conexão. Seus dados e anexos foram preservados; tente novamente.']);
  } finally {
    button.disabled = false;
    button.querySelector('span').textContent = 'Gerar ofício';
  }
});

document.querySelector('#signature-preset').addEventListener('change', event => {
  const signature = JSON.parse(event.target.selectedOptions[0].dataset.signature);
  for (const [field, value] of Object.entries(signature)) document.getElementById(field).value = value;
});
