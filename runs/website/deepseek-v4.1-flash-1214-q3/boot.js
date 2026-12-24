(function () {
  'use strict';
  const DM = window.DM;
  if (!DM) return;
  DM.initCore();
  DM.renderLadder();
  DM.renderDragon();
  DM.renderSong();
  DM.renderHalite();
  DM.renderWebArchive();
  DM.initNav();
  DM.initReveals();
  document.documentElement.classList.add('ready');
})();
