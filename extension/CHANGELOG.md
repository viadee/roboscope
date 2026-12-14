# Change Log
RobotFramework Recorder

## [0.9.1]
- RoboScope browser sessions: a command stream that breaks (the server restarts, the network
  goes away) is opened again with the attachment for up to a minute, so the session goes on;
  the tab is unmarked only when it cannot reconnect or the server has ended the session

## [0.9.0]
- RoboScope browser sessions: the side panel lists the assistant's sessions that wait for a
  tab, attaches the active tab on a click when it shows an address of the target, and
  detaches on a click, when the tab closes or when the server ends the session
- The attached tab is marked with a badge on the extension icon and a frame in the page
  that takes no clicks
- The extension executes the session's steps (Go To, Click, Fill Text, Type Text, Press Keys,
  Select Options By, Check Checkbox, Hover, Get Text, Get Attribute, Wait For Elements State)
  and observations (Observe Page, Count Matches, Take Screenshot) in the attached tab, after
  checking the tab's address against the target's addresses

## [0.6.2]
- Remove unused `activeTab` version from extension permissions

## [0.6.1]
- Fixed bug causing all XPath locators to use indices instead of heuristics for locator strategies.

## [0.6.0]
- Improved design and visuals
- Added "info mode"
- Fix storing radio selections

## [0.5.0]
- Make XPath highlighting work better
- Fix confusing icons
- Add separate Status element from main output area
- Make main output area more clear

## [0.4.0]
- Add XPath highlighting
- Add clear button

## [0.2.0]
- Add RobotFramework Recorder style icons and branding
- Remove need for "all-pages" permission

## [0.1.0]
- Add option to toggle between robotframework-browser and SeleniumLibrary code generation

Original Robocorder (originally hosted at https://github.com/sohwendy/Robotcorder and authored by Wendy)
## [0.4.0] 22 Sept 2018
- Add hidden option to customise the locators
- Bump up devDependencies versions

## [0.3.0] 24 Oct 2017
- Add Pause feature
- Fix Scan bug
- Minor update to analytic tracking on version

## [0.2.0] 18 Oct 2017
- Add Copy feature to allow copying of script into clipboard
- Closes the browser after the test
- Change to 4 spacing. Originally using 2 spaces
- Major refactor include adding test and eslint
- Use 'npm run export' as alternative to using './script/export.command'
- Skip addition of verification of element before browser is open
- Add Travis CI

## [0.1.9] 19 Jun 2017
- Add Sleep 3s into Settings to slow down action execution
- Add Check Element into Settings to verify presence of element
- Set all_frames=true in manifest to listen to all the frames. Possible performance degradation for page with many elements
- Remove all tabs permissions to prevent recording on other tabs.
