package pt.utl.ist.elab.driver.condensadorcilindrico.processors;

import java.util.logging.Logger;
import pt.utl.ist.elab.driver.serial.stamp.transproc.AbstractStampProcessor;
import pt.utl.ist.elab.driver.serial.stamp.transproc.StampCommand;

public class StampCCProcessor extends AbstractStampProcessor {
   public static final String COMMAND_IDENTIFIER = "C";
   public static final String CAPACITY = "CAPACITY";
   public static final String DISTANCE = "DISTANCE";
   private static final Logger LOGGER = Logger.getLogger(StampCCProcessor.class.getName());

   public StampCCProcessor() {
      super("C");
   }

   public boolean process(StampCommand command) {
      boolean messageProcessed = false;
      if (command != null && command.getCommand() != null && !command.getCommand().isEmpty()) {
         LOGGER.finest("Going to process a new Command: " + command.getCommand());
         String[] splitedCommand = command.getCommand().split("\t");
         LOGGER.finest("Splitting it into : " + splitedCommand.length + " parts as follows:");
         int i = 0;

         for(String part : splitedCommand) {
            LOGGER.finest(i++ + ": " + part);
         }

         LOGGER.finest("starting to interpret it now...");
         if (command.getCommandIdentifier().equalsIgnoreCase("C") && splitedCommand != null && splitedCommand.length >= 2) {
            if ("PARAMETROS".equals(splitedCommand[0])) {
               messageProcessed = false;
            } else {
               try {
                  LOGGER.finest("PROCESSING the following as the capacity: " + splitedCommand[0]);
                  Float capacity = Float.parseFloat(splitedCommand[0]) / 1000.0F;
                  command.addCommandData("CAPACITY", capacity);
                  LOGGER.finest("got us Capacity as: " + capacity);
                  LOGGER.finest("PROCESSING the following as the distance: " + splitedCommand[1]);
                  Float distance = Float.parseFloat(splitedCommand[1]) / 2.9385965F;
                  command.addCommandData("DISTANCE", distance);
                  LOGGER.finest("got us Distance as: " + distance);
                  messageProcessed = true;
                  command.setData(true);
               } catch (NumberFormatException var9) {
                  LOGGER.warning("Couldn't parse the numbers");
                  messageProcessed = false;
               }
            }

            LOGGER.finest("setting this command as " + (messageProcessed ? "" : "NOT ") + " Processed!");
            return messageProcessed;
         } else {
            LOGGER.warning("Couldn't process this command: " + command.getCommand());
            messageProcessed = false;
            return messageProcessed;
         }
      } else {
         LOGGER.finest("Ok got a null command or a command without any command in it!");
         return messageProcessed;
      }
   }

   public boolean isData() {
      return true;
   }
}
