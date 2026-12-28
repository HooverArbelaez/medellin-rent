// Run once in your own Google account. No web app or public endpoint.
function setup() {
  const p = PropertiesService.getUserProperties();
  if (p.getProperty('form')) throw Error('Already created. Check Google Drive.');
  const form = FormApp.create('La Cruz | Arriendos', false);
  p.setProperty('form',form.getId());
  if (!form.supportsAdvancedResponderPermissions()) throw Error('Use a new restricted Form.');
  const sheet = SpreadsheetApp.create('La Cruz | Private intake');
  sheet.setSpreadsheetTimeZone('America/Bogota');
  DriveApp.getFileById(sheet.getId()).setSharing(DriveApp.Access.PRIVATE, DriveApp.Permission.NONE);
  DriveApp.getFileById(form.getId()).setSharing(DriveApp.Access.PRIVATE, DriveApp.Permission.NONE);
  form.setDescription('Solo arriendos mensuales en Manrique. Omite nombres, teléfonos y direcciones exactas.');
  form.addParagraphTextItem().setTitle('Texto').setRequired(true);
  form.addMultipleChoiceItem().setTitle('Fuente').setChoiceValues(['Facebook','Marketplace','WhatsApp','Aviso','Portal','Otro']).setRequired(true);
  form.addDateItem().setTitle('Fecha').setIncludesYear(true).setRequired(true);
  ['Enlace','Barrio','Canon','m2','Alcobas','Notas'].forEach(x=>form.addTextItem().setTitle(x));
  form.setDestination(FormApp.DestinationType.SPREADSHEET,sheet.getId());
  form.setPublishingSummary(false);
  form.setCollectEmail(false);
  form.addPublishedReader(Session.getEffectiveUser().getEmail());
  // Publish manually after checking General access = Restricted.
}
