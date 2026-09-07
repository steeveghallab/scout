2026-09-07T10:31:34 | HEAD+GET_range | https://api.adzuna.com/v1/api/jobs/es/search/1 | 400 | 400 text/html | <!DOCTYPE html> <html> <!-- This file is managed by Chef -->    
2026-09-07T10:31:36 | HEAD+GET_range | https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search | 401 | 401 
2026-09-07T10:31:38 | skipped-partial | https://remoteok.com/api | — | live but probe IP 403 (cloudflare); attribution required
2026-09-07T10:31:38 | skipped-verified | https://remotive.com/api/remote-jobs | — | <=4 pulls/day; no republishing to 3rd parties
2026-09-07T10:31:38 | skipped-verified | https://himalayas.app/jobs/api | — | cursor pagination; salary+timezone metadata
2026-09-07T10:31:38 | skipped-verified | https://jobicy.com/api/v2/remote-jobs | — | geo=europe filter; open-source repo
2026-09-07T10:31:38 | skipped-verified | https://www.arbeitnow.com/api/job-board-api | — | only genuinely free DACH/EU feed
2026-09-07T10:31:38 | skipped-verified | https://www.themuse.com/api/public/jobs | — | ENDPOINT MOVED from /v2/jobs; 3600/hr with free key
2026-09-07T10:31:38 | skipped-verified | https://www.reed.co.uk/api/1.0/search | — | UK only; free HTTP-Basic key
2026-09-07T10:31:38 | skipped-verified | https://findwork.dev/api/jobs/ | — | tech-only; free token header
2026-09-07T10:31:39 | HEAD+GET_range | https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v6/jobs | 403 | 403 text/plain
2026-09-07T10:31:40 | skipped-verified | https://landing.jobs/api/v1/jobs | — | alive & free; Iberia + remote
2026-09-07T10:31:41 | HEAD+GET_range | https://jooble.org/api/ | 403 | 403 text/html; charset=UTF-8 | <!DOCTYPE html><html lang="en-US"><head><title>Ju
2026-09-07T10:31:42 | skipped-verified | https://recrute.francetravail.org/handlers/offerRss.ashx?LCID=1036 | — | Rss_JobFamily/Rss_SalaryRange filters; FT own vacancies only
2026-09-07T10:31:42 | skipped-verified | https://weworkremotely.com/categories/remote-product-jobs.rss | — | also remote-management-and-finance-jobs.rss
2026-09-07T10:31:42 | skipped-verified | https://jobspresso.co/feed/?post_type=job_listing | — | WP feed; low volume
2026-09-07T10:31:42 | skipped-partial | https://nodesk.co/remote-jobs/index.xml | — | feed maintained; probe IP 403
2026-09-07T10:31:42 | skipped-partial | https://www.tecnoempleo.com/ofertas-empleo-rss.php | — | landing page only; need role-city feed URL
2026-09-07T10:31:42 | skipped-dead | https://www.infojobs.net/trabajos.feed | — | HTTP 456 bot-block reproduced; use OAuth REST API instead
2026-09-07T10:31:42 | skipped-dead | https://www.workingnomads.com/api/exposed_jobs/ | — | no response; no feed link on site
2026-09-07T10:31:42 | skipped-pattern | https://boards-api.greenhouse.io/v1/boards/{token}/jobs | — | URL template — use --ats <company> to probe a real slug
2026-09-07T10:31:42 | skipped-pattern | https://api.lever.co/v0/postings/{token}?mode=json | — | URL template — use --ats <company> to probe a real slug
2026-09-07T10:31:42 | skipped-pattern | https://api.ashbyhq.com/posting-api/job-board/{token} | — | URL template — use --ats <company> to probe a real slug
2026-09-07T10:31:42 | skipped-pattern | https://{token}.recruitee.com/api/offers/ | — | URL template — use --ats <company> to probe a real slug
2026-09-07T10:31:42 | skipped-pattern | https://{token}.jobs.personio.de/xml | — | URL template — use --ats <company> to probe a real slug
2026-09-07T10:31:42 | skipped-pattern | https://{token}.teamtailor.com/jobs.rss | — | URL template — use --ats <company> to probe a real slug
2026-09-07T10:31:42 | skipped-pattern | https://apply.workable.com/api/v1/widget/accounts/{token} | — | URL template — use --ats <company> to probe a real slug
2026-09-07T10:31:42 | skipped-pattern | https://api.smartrecruiters.com/v1/companies/{token}/postings | — | URL template — use --ats <company> to probe a real slug
2026-09-07T10:31:42 | skipped-verified | https://boards-api.greenhouse.io/v1/boards/typeform/jobs | — | BCN; greenhouse token typeform
2026-09-07T10:31:42 | skipped-verified | https://boards-api.greenhouse.io/v1/boards/wallapop/jobs | — | BCN; greenhouse token wallapop; all Barcelona
2026-09-07T10:31:42 | skipped-verified | https://boards-api.greenhouse.io/v1/boards/newrelic/jobs | — | BCN eng hub; greenhouse token newrelic
2026-09-07T10:31:42 | skipped-verified | https://api.smartrecruiters.com/v1/companies/DeliveryHero/postings | — | Glovo folded into Delivery Hero; 983 postings
2026-09-07T10:31:42 | skipped-verified | https://api.ashbyhq.com/posting-api/job-board/perk | — | TravelPerk rebranded Perk; ashby slug perk
2026-09-07T10:31:42 | skipped-verified | https://raw.githubusercontent.com/remote-es/remotes/master/README.md | — | ~400 companies; plain markdown; parse careers links
2026-09-07T10:31:42 | skipped-verified | https://www.mindtheproduct.com/jobs/ | — | JS-rendered; no RSS/feed/sitemap
2026-09-07T10:31:42 | skipped-partial | https://scrumalliance.careerwebsite.com/jobseeker/search/results/ | — | YM Careers platform; DNS blocked from probe IP; find real RSS URL
2026-09-07T10:31:42 | skipped-verified | https://careers.agilealliance.org/ | — | ColdFusion server-rendered; no RSS visible
2026-09-07T10:31:42 | skipped-verified | https://4dayweek.io/remote-jobs | — | ~7500 jobs; no anti-bot; no API/RSS
2026-09-07T10:31:42 | skipped-dead | https://www.remoterocketship.com/ | — | 403 bot-block; partial paywall
2026-09-07T10:31:42 | skipped-dead | https://jennywanger.com/job-board/ | — | The Product Ops Job Board Has Closed
2026-09-07T10:31:42 | skipped-dead | https://pallet.com | — | Pallet shut job-board product 2024-04-27
2026-09-07T10:31:42 | skipped-dead | https://www.scrum.org/careers/job-board | — | Scrum.org has no job board
2026-09-07T10:31:43 | HEAD+GET_range | https://scrum-league.org/tribune/a-la-une/vivier-demplois-agile/ | 206 | 206 text/html; charset=UTF-8 | <!DOCTYPE html> <!--[if IE 9 ]>   <html class="no
2026-09-07T10:31:45 | HEAD+GET_range | https://www.frenchproduit.com | 200 | 200 text/html; charset=utf-8 | <!doctype html> <html class="" lang="fr">     <he
2026-09-07T10:31:55 | HEAD+GET_range | https://www.reforge.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="en">   <head>     <li
2026-09-07T10:31:57 | HEAD+GET_range | https://www.linkedin.com/jobs/ | 999 | 999 text/html | <html><head> <script type="text/javascript"> window.onload = fun
2026-09-07T10:32:00 | HEAD+GET_range | https://es.indeed.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html     dir="ltr"     lang="es"
2026-09-07T10:32:02 | HEAD+GET_range | https://www.welcometothejungle.com/fr | 202 | 202 text/html; charset=UTF-8
2026-09-07T10:32:04 | HEAD+GET_range | https://www.apec.fr | 200 | 200 text/html;charset=UTF-8 | <!doctype html> <html class="no-js" lang="fr"> <he
2026-09-07T10:32:07 | HEAD+GET_range | https://www.jobs.ch | 200 | 200 text/html; charset=utf-8 | <!doctype html> <html lang="de">   <head>     <me
2026-09-07T10:32:10 | HEAD+GET_range | https://www.empleate.gob.es | 206 | 206 text/html | <!DOCTYPE html><html lang="es" id="ng-app" data-ng-app="pueApp" 
2026-09-07T10:32:13 | HEAD+GET_range | https://www.getmanfred.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="es"><head><meta charSe
2026-09-07T10:32:17 | HEAD+GET_range | https://www.jobfluent.com/jobs-barcelona | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="en"> <head>   <meta c
2026-09-07T11:01:39 | HEAD+GET_range | https://api.infojobs.net/api/7/offer | 401 | 401 application/json | {"error":"102","error_description":"Client credentials no
2026-09-07T11:01:42 |  | https://www.keljob.com | 0 | ssl-error: HTTPSConnectionPool(host='www.keljob.com', port=443): Max retries exc
2026-09-07T11:02:13 |  | https://www.jobatus.es | 0 | error: HTTPSConnectionPool(host='www.jobatus.es', port=443): Read timed out. (re
2026-09-07T11:02:15 |  | https://careers.pmi.org | 0 | DNS failure
2026-09-07T11:02:17 | HEAD+GET_range | https://www.lennysjobs.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en"><head><meta charSe
2026-09-07T11:02:20 | HEAD+GET_range | https://dailyremote.com/remote-product-jobs | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="en"> <head>   <title>
2026-09-07T11:02:22 | HEAD | https://www.usebraintrust.com/job-boards/agile | 403 | connection error: ('Connection aborted.', BadStatusLine('ipsis;\n'))
2026-09-07T11:02:27 | HEAD+GET_range | https://www.remotefr.com | 200 | 200 text/html | <!DOCTYPE html> <html lang="fr">   <head>     <meta charset="utf
2026-09-07T11:02:30 | HEAD+GET_range | https://jobs.makesense.org | 200 | 200 text/html; charset=utf-8 | <!doctype html> <html data-n-head-ssr lang="fr-FR
2026-09-07T11:02:33 | HEAD+GET_range | https://www.dynamitejobs.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="en" class="notranslat
2026-09-07T11:02:37 | HEAD+GET_range | https://productschool.com/jobs | 404 | 404 text/html; charset=utf-8 | <!DOCTYPE html><html id="__next_error__"><head><m
2026-09-07T11:02:42 | HEAD+GET_range | https://www.glassdoor.com/Job/jobs.htm | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="es" xmlns:fb="http://w
2026-09-07T11:02:44 | HEAD+GET_range | https://wellfound.com/jobs | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en"><head><meta charSe
2026-09-07T11:02:46 | HEAD+GET_range | https://www.hellowork.com | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="fr-fr"     class="scr
2026-09-07T11:02:49 | HEAD+GET_range | https://www.cadremploi.fr | 206 | 206 text/html;charset=ISO-8859-15 | <!DOCTYPE html> <html lang="fr"> <head>     
2026-09-07T11:02:51 | HEAD+GET_range | https://api.job-room.ch/jobAdvertisements/v1 | 401 | 401 application/problem+json | {"type":"https://job-room.ch/problem/problem-with
2026-09-07T11:02:53 | HEAD+GET_range | https://www.malt.es | 200 | 200 text/html;charset=utf-8 | <!DOCTYPE html><html  lang="es-ES"><head><meta cha
2026-09-07T11:02:55 | HEAD+GET_range | https://www.malt.fr | 200 | 200 text/html;charset=utf-8 | <!DOCTYPE html><html  lang="fr-FR"><head><meta cha
2026-09-07T11:02:57 |  | https://fr.free-work.com | 0 | DNS failure
2026-09-07T11:03:00 | HEAD+GET_range | https://www.shakers.eu | 200 | 200 text/html | ï»¿<!DOCTYPE html> <html lang="en" xmlns="http://www.w3.org/199
2026-09-07T11:03:02 | HEAD+GET_range | https://www.freelancermap.com/project-feed.xml | 404 | 404 text/html; charset=UTF-8 | <!DOCTYPE html> <html xmlns="http://www.w3.org/19
2026-09-07T11:03:05 | HEAD | https://api.lever.co/v0/postings/thiga | 200 | 200 application/json; charset=utf-8
2026-09-07T11:03:07 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/hubvisory/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:03:26 | HEAD+GET_range | https://empleo.trovit.es | 403 | 403 text/html | <!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN" "
2026-09-07T12:03:28 | HEAD+GET_range | https://jobgether.com | 200 | 200 text/html | <!DOCTYPE html><html lang="en" class="scroll-smooth"> <head><met
2026-09-07T12:03:30 | HEAD+GET_range | https://ticjob.es | 200 | 200 text/html;charset=UTF-8 | <!DOCTYPE html> <html lang="es" dir="ltr" xmlns="h
2026-09-07T12:03:34 | HEAD+GET_range | https://www.workingnomads.com/jobs?category=management&format=rss | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html>  <html lang="en-us" ng-app="WnJob
2026-09-07T12:03:36 | HEAD+GET_range | https://jobs.kairosds.com | 200 | 200 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="es"> <head>     <meta
2026-09-07T12:03:39 | HEAD+GET_range | https://www.paradigmadigital.com/empleo/ofertas/agile-coach/ | 200 | 200 text/html | <!DOCTYPE html> <html lang="es">     <head>         <meta charse
2026-09-07T12:03:41 | HEAD+GET_range | https://www.sngular.com/careers/ | 404 | 404 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="en">     <head>      
2026-09-07T12:03:43 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/preply/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:03:50 | HEAD+GET_range | https://api.lever.co/v0/postings/cabify | 404 | 404 application/json; charset=utf-8 | {"ok":false,"error":"Document not found"}
2026-09-07T12:03:53 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/redpoints/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:03:55 | HEAD | https://api.smartrecruiters.com/v1/companies/Wallbox/postings | 200 | 200 application/json; charset=utf-8
2026-09-07T12:03:57 | HEAD | https://boards-api.greenhouse.io/v1/boards/gitlab/jobs | 200 | 200 application/json
2026-09-07T12:03:59 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/automattic/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:04:11 | HEAD | https://boards-api.greenhouse.io/v1/boards/remotecom/jobs | 200 | 200 application/json
2026-09-07T12:04:14 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/deel/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:04:16 | HEAD | https://boards-api.greenhouse.io/v1/boards/n26/jobs | 200 | 200 application/json
2026-09-07T12:04:31 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/revolut/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:04:33 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/qonto/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:04:35 | HEAD | https://boards-api.greenhouse.io/v1/boards/dataiku/jobs | 200 | 200 application/json
2026-09-07T12:04:37 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/contentsquare/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:04:39 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/aircall/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:04:42 | HEAD+GET_range | https://api.lever.co/v0/postings/back-market | 404 | 404 application/json; charset=utf-8 | {"ok":false,"error":"Document not found"}
2026-09-07T12:04:44 | HEAD | https://boards-api.greenhouse.io/v1/boards/doctolib/jobs | 200 | 200 application/json
2026-09-07T12:04:46 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/blablacar/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:04:48 | HEAD | https://boards-api.greenhouse.io/v1/boards/mirakl/jobs | 200 | 200 application/json
2026-09-07T12:04:50 | HEAD+GET_range | https://boards-api.greenhouse.io/v1/boards/payfit/jobs | 404 | 404 application/json | {"status":404,"error":"Job not found"}
2026-09-07T12:04:52 | HEAD+GET_range | https://www.comet.co | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- This site was created in Webf
2026-09-07T12:04:55 | HEAD+GET_range | https://www.lehibou.com | 200 | 200 text/html;charset=utf-8 | <!DOCTYPE html><html  lang="fr-FR"><head><meta cha
2026-09-07T12:13:15 | HEAD+GET_range | https://www.talent.com/fr | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="es"><head><meta charSe
2026-09-07T12:13:18 | HEAD+GET_range | https://www.jobijoba.com | 200 | 200 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="fr-FR"> <head>     <m
2026-09-07T12:13:20 | HEAD+GET_range | https://fr.jobrapido.com | 200 | 200 text/html; utf-8=;charset=UTF-8 | <!DOCTYPE html> <html lang="fr-fr"   class
2026-09-07T12:13:23 | HEAD+GET_range | https://fr.indeed.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html     dir="ltr"     lang="fr"
2026-09-07T12:13:25 | HEAD+GET_range | https://www.regionsjob.com | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="fr-fr"     class="scr
2026-09-07T12:13:27 | HEAD+GET_range | https://www.chooseyourboss.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html> <head> <link rel="styleshe
2026-09-07T12:13:29 | HEAD+GET_range | https://www.lesjeudis.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="fr" class="h-full dm_s
2026-09-07T12:13:32 | HEAD+GET_range | https://www.meteojob.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html xmlns="http://www.w3.org/19
2026-09-07T12:13:34 | HEAD+GET_range | https://www.jobteaser.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html data-stack="nextjs-jobteaser
2026-09-07T12:13:36 | HEAD+GET_range | https://lespepitestech.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="fr" dir="ltr"   xmlns
2026-09-07T12:13:40 | HEAD+GET_range | https://lafrenchtech.com | 206 | 206 text/html; charset=UTF-8 | <!doctype html> <html lang="fr-FR" >  <head>     
2026-09-07T12:13:42 | HEAD+GET_range | https://www.collective.work | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- Last Published: Wed Aug 12 20
2026-09-07T12:13:45 | HEAD+GET_range | https://www.404works.com | 200 | 200 text/html; charset=UTF-8 | <!doctype html> <html lang="fr"> 	<head>         
2026-09-07T12:13:47 | HEAD+GET_range | https://www.cremedelacreme.io | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- Last Published: Thu Sep 03 20
2026-09-07T12:13:52 | HEAD+GET_range | https://www.scrum.fr | 200 | 200 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="fr-FR"> <head> <meta 
2026-09-07T12:13:54 | HEAD+GET_range | https://agile-france.org | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="fr">   <head>     <me
2026-09-07T12:13:57 | HEAD+GET_range | https://www.meetup.com/cara-lyon/ | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en-US"><head><meta cha
2026-09-07T12:13:59 | HEAD+GET_range | https://www.meetup.com/agileparismeetup/ | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en-US"><head><meta cha
2026-09-07T12:14:03 | HEAD+GET_range | https://www.meetup.com/Scrum-et-Agilite-a-Paris-Scrum-Alliance-User-group/ | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en-US"><head><meta cha
2026-09-07T12:14:05 | HEAD+GET_range | https://www.meetup.com/Paris-Scaled-Agile-Framework-SAFe-Meetup | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en-US"><head><meta cha
2026-09-07T12:14:08 | HEAD+GET_range | https://www.licornesociety.com/recrutement/product | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE html><html lang="fr"> <head><meta chars
2026-09-07T12:14:10 | HEAD+GET_range | https://lity.so/cabinet/product/ | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="fr"><head><meta charSe
2026-09-07T12:14:12 | HEAD+GET_range | https://www.wefiit.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- Last Published: Thu Aug 20 20
2026-09-07T12:14:14 |  | https://www.monsieurguiz.com | 0 | ssl-error: ('Connection aborted.', ConnectionResetError(10054, 'An existing conn
2026-09-07T12:14:16 | HEAD+GET_range | https://www.millenials.io | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- Last Published: Tue Jun 30 20
2026-09-07T12:14:19 | HEAD+GET_range | https://ageelink.com | 200 | 200 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="fr-FR" prefix="og: ht
2026-09-07T12:14:22 | HEAD+GET_range | https://www.hibyrd.fr/nos-expertises/agilite.html | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html>  <html>  <head>     <!-- Google T
2026-09-07T12:14:25 | HEAD+GET_range | https://www.urbanlinker.com | 200 | 200 text/html; charset=UTF-8 | <!doctype html> <html lang="fr">     <head>      
2026-09-07T12:14:31 | HEAD+GET_range | https://www.aravati.fr | 206 | 206 text/html; charset=UTF-8 | <!doctype html> <html class="no-js" id="html">  <
2026-09-07T12:14:33 | HEAD+GET_range | https://www.getpro.co | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html data-dpl-id="dpl_5i9SvdDKp45
2026-09-07T12:14:35 | HEAD+GET_range | https://www.hays.fr | 200 | 200 text/html;charset=UTF-8 | <!DOCTYPE html>
2026-09-07T12:14:37 | HEAD+GET_range | https://www.robertwalters.fr | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE HTML> <html lang="fr-FR">     <head>   
2026-09-07T12:14:40 | HEAD+GET_range | https://www.pagepersonnel.fr | 200 | 200 text/html; charset=UTF-8 | <!DOCTYPE html><html lang="fr" dir="ltr" prefix="
2026-09-07T12:14:43 | HEAD+GET_range | https://www.jobscout24.ch | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="de"> <head>     <t
2026-09-07T12:14:46 | HEAD+GET_range | https://joinup.ch | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html lang="en" class="scrollbar-t
2026-09-07T12:14:47 | HEAD+GET_range | https://swissdevjobs.ch | 206 | 206 text/html; charset=utf-8 | <!doctype html><html><head><title data-react-helm
2026-09-07T12:14:50 | HEAD+GET_range | https://www.emploi-romandie.ch | 403 | 403 text/html; charset=iso-8859-1 | <!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01
2026-09-07T12:14:53 | HEAD+GET_range | https://jobs.epfl.ch | 200 | 200 text/html; charset=UTF-8 | <!doctype html> <html lang="en-GB"> <head> 	<meta
2026-09-07T12:14:55 | HEAD+GET_range | https://www.startupticker.ch/en/jobs | 206 | 206 text/html; charset=UTF-8 | <!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Tran
2026-09-07T12:14:58 | HEAD+GET_range | https://tietalent.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><html translate="no" data-scroll-b
2026-09-07T12:15:01 | HEAD+GET_range | https://www.jobtic.ch | 206 | 206 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="fr" prefix="og: http:
2026-09-07T12:15:04 | HEAD+GET_range | https://www.jobup.ch | 200 | 200 text/html; charset=utf-8 | <!doctype html> <html lang="fr">   <head>     <me
2026-09-07T12:15:06 | HEAD+GET_range | https://fr.jooble.org/api/ | 403 | 403 text/html; charset=UTF-8 | <!DOCTYPE html><html lang="en-US"><head><title>Ju
2026-09-07T12:15:09 | HEAD+GET_range | https://data.usajobs.gov/api/search | 401 | 401 application/problem+json; charset=utf-8 | {"type":"https://tools.ietf.org/ht
2026-09-07T12:15:11 | HEAD+GET_range | http://public.api.careerjet.net/search | 206 | 206 text/plain; charset=UTF-8 | {"error":"missing param user_ip or user_agent","
2026-09-07T12:15:13 | HEAD+GET_range | https://www.whatjobs.com | 403 | 403 text/html; charset=UTF-8 | <!DOCTYPE html><html lang="en-US"><head><title>Ju
2026-09-07T12:15:15 | HEAD+GET_range | https://www.talroo.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html><!-- Last Published: Fri Sep 04 20
2026-09-07T12:15:16 | skipped-dead | https://www.producthunt.com | — | Product Hunt shut its jobs board years ago; not retrievable
2026-09-07T12:15:16 | skipped-dead | https://pangian.com | — | site redirects to farewell page; defunct community remote board
2026-09-07T12:15:46 |  | https://remote.co | 0 | error: HTTPSConnectionPool(host='remote.co', port=443): Read timed out. (read ti
2026-09-07T12:15:50 | HEAD+GET_range | https://agileeducation.org/scrum-careers-jobs/ | 206 | 206 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="en-US"> <head> 	<meta
2026-09-07T12:15:52 | HEAD+GET_range | https://thescrummaster.co.uk | 403 | 403 text/html | <!DOCTYPE html> <html lang="en"> <head>     <meta charset="utf-8
2026-09-07T12:15:55 | HEAD+GET_range | https://age-of-product.com/hands-on-agile-on-slack/ | 200 | 200 text/html; charset=UTF-8 | <!doctype html>  <!--[if lt IE 7]><html lang="en-
2026-09-07T12:16:00 | HEAD+GET_range | https://agileuprising.com | 403 | 403 text/html | <!DOCTYPE html> <html lang="en"> <head>     <meta charset="utf-8
2026-09-07T12:16:03 | HEAD+GET_range | https://productledalliance.com | 206 | 206 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="en"> <head>      
2026-09-07T12:16:05 | HEAD+GET_range | https://womeninproduct.com | 200 | 200 text/html; charset=utf-8 | <!DOCTYPE html> <html lang="en"> <head>   <meta c
2026-09-07T12:16:07 | HEAD+GET_range | https://germantechjobs.de | 206 | 206 text/html; charset=utf-8 | <!doctype html><html><head><title data-react-helm
2026-09-07T12:16:10 | HEAD+GET_range | https://careers.roche.com | 200 | 200 text/html; charset=UTF-8 | <!doctype html>  <html lang="en" data-ph-id="ph-p
2026-09-07T12:16:13 | HEAD+GET_range | https://novartis.com/careers | 206 | 206 text/html; charset=UTF-8 | <!DOCTYPE html> <html lang="en" dir="ltr" prefix=
